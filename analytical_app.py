import json
import pandas as pd
import numpy as np
import dash
from dash import dcc, html, Input, Output, State
from analytical_tasks.first_task import analyze_time_of_reaction, time_statistics, create_cluster_bar_chart_for_time_of_reaction
from analytical_tasks.second_task import analyze_speed_overall, analyze_speed_at_control_points, create_plotly_histogram, create_time_pie_chart, create_speed_bar_chart
from analytical_tasks.third_task import average_speed, create_cluster_bar_chart_for_speed
from utils.data_tools import add_info_about_train, parse_date_in_summary, filenameload, format_time, get_coord_range
from layout import create_layout
import base64
import io
import time

app = dash.Dash(__name__, suppress_callback_exceptions=True)

global_df_all = None
global_df_second = None
global_df_with_object = None
global_summary_file = None
summary_file_loaded = False


def parse_contents(contents, filename):
    print(f"Парсинг файла: {filename}")
    content_type, content_string = contents.split(',')
    decoded = base64.b64decode(content_string)
    try:
        if filename.endswith('.xlsx'):
            df = pd.read_excel(io.BytesIO(decoded), parse_dates=['Время'], date_format='%d.%m.%Y %H:%M:%S',usecols=['Время', 'Факт. скорость', 'Допуст. скорость', 'Координата', 'Вид цели', 'Расст. до цели', 'Светофор'])
            df['Факт. скорость'] = df['Факт. скорость'].str.replace(' км/ч', '', regex=False).astype(float)
            df['Допуст. скорость'] = df['Допуст. скорость'].str.replace(' км/ч', '', regex=False).astype(float)
            df['Координата'] = df['Координата'].str.replace(',', '.', regex=False).str.strip().astype(float, errors='ignore')
            print(f"Файл {filename} успешно спарсен")
            return df
    except Exception as e:
        print(f"Ошибка парсинга {filename}: {e}")
    return None


def process_uploaded_files(list_of_contents, list_of_names):
    global global_df_all, global_df_second, global_df_with_object, global_summary_file
    start_time = time.time()

    if global_summary_file is None:
        return False

    dfs = []
    for content, filename in zip(list_of_contents, list_of_names):
        df = parse_contents(content, filename)
        if df is not None:
            add_info_about_train(filename, df, global_summary_file)
            dfs.append(df)

    if dfs:
        new_df = pd.concat(dfs, ignore_index=True)
        if global_df_all is not None and not global_df_all.empty:
            global_df_all = pd.concat([global_df_all, new_df], ignore_index=True)
        else:
            global_df_all = new_df
        global_df_second = global_df_all[
            global_df_all['Факт. скорость'] > 0].copy() if not global_df_all.empty else None
        global_df_with_object = global_df_second[
            global_df_second['Вид цели'] != '(нет)'] if global_df_second is not None else None
        print(f"Обработка файлов завершена за {time.time() - start_time:.2f} секунд")
        return True
    return False


app.layout = create_layout()


@app.callback(
    [Output('summary-file-status', 'children'),
     Output('upload-data', 'disabled')],
    Input('upload-summary', 'contents'),
    State('upload-summary', 'filename')
)

def update_summary_file(contents, filename):
    global global_summary_file, summary_file_loaded

    if contents is None:
        return html.Span("Сводный файл не загружен", className='status-error'), True

    try:
        content_type, content_string = contents.split(',')
        decoded = base64.b64decode(content_string)
        if filename.endswith('.xlsx'):
            summary_file = pd.read_excel(io.BytesIO(decoded))
            summary_file['Дата'] = summary_file['Дата'].apply(parse_date_in_summary)
            global_summary_file = summary_file
            summary_file_loaded = True
            return html.Span(f"Сводный файл загружен: {filename}", className='status-success'), False
    except Exception as e:
        return html.Span(f"Ошибка загрузки сводного файла: {str(e)}", className='status-error'), True

    return html.Span("Некорректный формат сводного файла", className='status-error'), True


@app.callback(
    [Output('uploaded-files-list', 'children'),
     Output('uploaded-files-store', 'data'),
     Output('analysis-content', 'children'),
     Output('analysis-content', 'style'),
     Output('loading-state', 'data'),
     Output('coord-range-store', 'data')],
    [Input('upload-data', 'contents'),
     Input({'type': 'remove-file', 'index': dash.dependencies.ALL}, 'n_clicks')],
    [State('upload-data', 'filename'),
     State('uploaded-files-store', 'data'),
     State('analysis-content', 'children'),
     State('loading-state', 'data'),
     State('coord-range-store', 'data')]
)
def handle_files(list_of_contents, remove_clicks, list_of_names, existing_files, current_analysis, loading_state,
                 coord_range):
    global global_df_all, global_df_second, global_df_with_object

    ctx = dash.callback_context
    triggered_id = ctx.triggered[0]['prop_id'] if ctx.triggered else None

    files = existing_files or []
    files_list = [
        html.Div([
            html.Span(file['name'], className='file-name'),
            html.Span('✖', id={'type': 'remove-file', 'index': i}, className='remove-button')
        ], className='file-item')
        for i, file in enumerate(files)
    ]
    analysis_content = current_analysis
    style = {'display': 'block' if current_analysis else 'none'}
    loading_state = loading_state or {'is_loading': False}

    if triggered_id and 'remove-file' in triggered_id:
        if not files or not any(remove_clicks):
            return files_list, files, analysis_content, style, {'is_loading': False}, coord_range

        try:
            triggered_dict = json.loads(triggered_id.split('.')[0].replace("'", "\""))
            index = triggered_dict['index']
            filename = files[index]['name']
            date, seria, route_number, wagon_number = filenameload(filename)
            files = [f for i, f in enumerate(files) if i != index]

            if global_df_all is not None and not global_df_all.empty:
                date = pd.to_datetime(date).date()
                global_df_all = global_df_all[
                    ~(
                            (global_df_all['Дата'].dt.date == date) &
                            (global_df_all['Серия'] == seria) &
                            (global_df_all['№ маршрута'] == route_number)
                    )
                ].copy()
                global_df_second = global_df_all[
                    global_df_all['Факт. скорость'] > 0].copy() if not global_df_all.empty else None
                global_df_with_object = global_df_second[
                    global_df_second['Вид цели'] != '(нет)'] if global_df_second is not None else None
                coord_min, coord_max = (
                    0, 1000) if global_df_second is None or global_df_second.empty else get_coord_range(
                    global_df_second)
                coord_range = [coord_min, coord_max]

            if files:
                analysis_content = create_analysis_content(coord_range)
                style = {'display': 'block'}
            else:
                global_df_all = None
                global_df_second = None
                global_df_with_object = None
                analysis_content = html.Div("Нет данных для анализа", className='no-data')
                style = {'display': 'none'}

            files_list = [
                html.Div([
                    html.Span(file['name'], className='file-name'),
                    html.Span('✖', id={'type': 'remove-file', 'index': i}, className='remove-button')
                ], className='file-item')
                for i, file in enumerate(files)
            ]
            return files_list, files, analysis_content, style, {'is_loading': False}, coord_range
        except (json.JSONDecodeError, KeyError) as e:
            return files_list, files, analysis_content, style, {'is_loading': False}, coord_range

    if list_of_contents:
        if global_summary_file is None:
            return (
                [html.Div("Сначала загрузите сводный файл", className='status-error')],
                files, analysis_content, style, {'is_loading': False}, coord_range
            )

        existing_names = {f['name'] for f in files}
        new_files = [
            {'name': name, 'content': content}
            for content, name in zip(list_of_contents, list_of_names)
            if name not in existing_names
        ]

        if new_files:
            loading_state['is_loading'] = True
            files.extend(new_files)
            if process_uploaded_files([f['content'] for f in new_files], [f['name'] for f in new_files]):
                coord_min, coord_max = (0, 1000) if global_df_second is None or global_df_second.empty else get_coord_range(global_df_second)
                coord_range = [coord_min, coord_max]
                analysis_content = create_analysis_content(coord_range)
                style = {'display': 'block'}
            else:
                files = [f for f in files if f['name'] not in [f['name'] for f in new_files]]

            files_list = [
                html.Div([
                    html.Span(file['name'], className='file-name'),
                    html.Span('✖', id={'type': 'remove-file', 'index': i}, className='remove-button')
                ], className='file-item')
                for i, file in enumerate(files)
            ]
            return files_list, files, analysis_content, style, {'is_loading': False}, coord_range

    return files_list, files, analysis_content, style, {'is_loading': False}, coord_range


@app.callback(
    Output('loading-placeholder', 'children'),
    Input('loading-state', 'data')
)
def update_loading_indicator(loading_state):
    if loading_state.get('is_loading', False):
        return html.Div("Загрузка файла...", className='loading-text')
    return html.Div()


@app.callback(
    [Output('analysis-content', 'children', allow_duplicate=True),
     Output('analysis-content', 'style', allow_duplicate=True),
     Output('coord-range-store', 'data', allow_duplicate=True)],
    Input('coord-slider', 'value'),
    State('coord-range-store', 'data'),
    prevent_initial_call=True
)
def update_analysis_on_coord_change(coord_range, current_coord_range):
    if coord_range is None:
        return html.Div("Нет данных для анализа", className='no-data'), {'display': 'none'}, current_coord_range
    return create_analysis_content(coord_range), {'display': 'block'}, coord_range

def create_analysis_content(coord_range):
    global global_df_all, global_df_second, global_df_with_object
    if global_df_all is None or global_df_all.empty:
        return html.Div("Нет данных для анализа", className='no-data')

    coord_min, coord_max = get_coord_range(global_df_second)

    filtered_df_all = global_df_all[
        (global_df_all['Координата'] >= coord_range[0]) &
        (global_df_all['Координата'] <= coord_range[1])
        ].copy() if not global_df_all.empty else pd.DataFrame()
    filtered_df_second = filtered_df_all[filtered_df_all['Факт. скорость'] > 0].copy() if not filtered_df_all.empty else pd.DataFrame()
    filtered_df_with_object = filtered_df_second[filtered_df_second['Вид цели'] != '(нет)'] if not filtered_df_second.empty else pd.DataFrame()

    if filtered_df_all.empty:
        return html.Div([
            html.Label("Выберите диапазон координат:", className='slider-label'),
            dcc.RangeSlider(
                id='coord-slider',
                min=coord_min,
                max=coord_max,
                step=0.1,
                value=coord_range,
                marks={i: str(i) for i in range(int(coord_min), int(coord_max) + 1, max(1, int((coord_max - coord_min) / 10)))},
                className='range-slider',
                tooltip={"placement": "bottom", "always_visible": False}
            ),
            html.Div("Нет данных в выбранном диапазоне координат", className='no-data')
        ], className='analysis-section')

    first_task = True
    df_results = analyze_time_of_reaction(filtered_df_all)

    if 'ID поездки' not in df_results.columns:
        first_task = False
    if first_task:
        total, avg_all, stats, cluster_dist_color, reaction_by_signal, avg_reaction_by_train = time_statistics(df_results)

    overall = analyze_speed_overall(filtered_df_second)
    object_based = analyze_speed_at_control_points(filtered_df_with_object)

    results = [{
        'время_в_пути': overall['way_time'].total_seconds(),
        'время_на_зелёный': overall['time_gyr'][0].total_seconds(),
        'время_на_жёлтый': overall['time_gyr'][1].total_seconds(),
        'время_на_красный': overall['time_gyr'][2].total_seconds(),
        'средняя_скорость_общая': overall['overall_speed_percent'],
        'средняя_скорость_зелёный': overall['green_speed_avg'],
        'средняя_скорость_жёлтый': overall['yellow_speed_avg'],
        'средняя_скорость_красный': overall['red_speed_avg'],
        'вся_скорость_на_зеленый': overall['green_speeds'],
        'вся_скорость_на_желтый': overall['yellow_speeds'],
        'вся_скорость_на_красный': overall['red_speeds'],
        'средняя_разность_скоростей': overall['mean_speed_diff'],
        'время_в_пути_с_целью': object_based['way_time'].total_seconds(),
        'время_на_зелёный_с_целью': object_based['time_gyr'][0].total_seconds(),
        'время_на_жёлтый_с_целью': object_based['time_gyr'][1].total_seconds(),
        'время_на_красный_с_целью': object_based['time_gyr'][2].total_seconds(),
        'средняя_скорость_общая_с_целью': object_based['overall_speed_percent'],
        'средняя_скорость_зелёный_с_целью': object_based['green_speed_avg'],
        'средняя_скорость_жёлтый_с_целью': object_based['yellow_speed_avg'],
        'средняя_скорость_красный_с_целью': object_based['red_speed_avg'],
        'скорость_на_зеленый_с_целью': object_based['green_speeds'],
        'скорость_на_желтый_с_целью': object_based['yellow_speeds'],
        'скорость_на_красный_с_целью': object_based['red_speeds'],
        'средняя_разность_скоростей_с_целью': object_based['mean_speed_diff'],
    }]

    res_df = pd.DataFrame(results)
    green_speeds_norm = np.concatenate(res_df['вся_скорость_на_зеленый'].values) / 100
    yellow_speeds_norm = np.concatenate(res_df['вся_скорость_на_желтый'].values) / 100
    red_speeds_norm = np.concatenate(res_df['вся_скорость_на_красный'].values) / 100
    green_speeds_to_point_norm = np.concatenate(res_df['скорость_на_зеленый_с_целью'].values) / 100
    yellow_speeds_to_point_norm = np.concatenate(res_df['скорость_на_желтый_с_целью'].values) / 100
    red_speeds_to_point_norm = np.concatenate(res_df['скорость_на_красный_с_целью'].values) / 100

    average_speed_value, df_clusters, fig = average_speed(filtered_df_second)

    df_clusters_display = df_clusters[['Интервал скорости (км/ч)', 'Доля (%)']].copy()
    df_clusters_display['Интервал скорости (км/ч)'] = df_clusters_display['Интервал скорости (км/ч)'].str.replace(r'[\[\)\)]', '', regex=True)
    df_clusters_display['Интервал скорости (км/ч)'] = df_clusters_display['Интервал скорости (км/ч)'].str.replace(',','-')
    table = html.Table([
        html.Thead(
            html.Tr([html.Th(col, className='table-header') for col in df_clusters_display.columns])
        ),
        html.Tbody([
            html.Tr([html.Td(df_clusters_display.iloc[i][col], className='table-cell') for col in df_clusters_display.columns])
            for i in range(len(df_clusters_display))
        ])
    ], className='data-table')
    speed_text = f"{average_speed_value:.1f} км/ч" if average_speed_value else "Нет данных"

    if first_task:
        reaction_table = html.Table([
            html.Thead(
                html.Tr([
                    html.Th("ID", className='table-header'),
                    html.Th("Маршрут №", className='table-header'),
                    html.Th("Среднее время реакции", className='table-header')
                ])
            ),
            html.Tbody([
                html.Tr([
                    html.Td(int(row['ID поездки']), className='table-cell'),
                    html.Td(int(row['№ маршрута']), className='table-cell'),
                    html.Td(format_time(row['Средняя реакция']), className='table-cell')
                ]) for idx, row in avg_reaction_by_train.iterrows()
            ])
        ], className='data-table')

        cluster_table = html.Table([
            html.Thead(
                html.Tr([
                    html.Th("Кластер", className='table-header'),
                    html.Th("Тип сигнала", className='table-header'),
                    html.Th("Доля", className='table-header')
                ])
            ),
            html.Tbody([
                html.Tr([
                    html.Td(row['Кластер'], className='table-cell'),
                    html.Td(row['Тип сигнала'], className='table-cell'),
                    html.Td(f"{row['Доля']:.1f}%", className='table-cell')
                ]) for idx, row in cluster_dist_color.iterrows()
            ])
        ], className='data-table')

        return html.Div([
            html.Label("Выберите диапазон координат:", className='slider-label'),
            dcc.RangeSlider(
                id='coord-slider',
                min=coord_min,
                max=coord_max,
                step=0.1,
                value=coord_range,
                marks={i: str(i) for i in
                       range(int(coord_min), int(coord_max) + 1, max(1, int((coord_max - coord_min) / 10)))},
                className='range-slider',
                tooltip={"placement": "bottom", "always_visible": False}
            ),
            html.H2("Ситуация 1: Анализ времени реагирования", className='section-title'),
            html.Div([
                html.Div([
                    html.Div([
                        html.Div([
                            html.H4("Всего поездов", className='card-title'),
                            html.P(f"{total}", className='card-value')
                        ], className='card metric-card-big'),
                        html.Div([
                            html.H4("Общее среднее время реагирования", className='card-title'),
                            html.P(f"{format_time(avg_all)}", className='card-value')
                        ], className='card metric-card-big'),
                    ], className='card-container'),
                    html.Div([
                        html.H4("Среднее время реагирования (по каждому поезду):", className='card-title'),
                        reaction_table
                    ], className='card metric-card'),
                ], className='row-container'),
                html.H3("Кластеризация времени реакции с учётом показаний сигнала:", className='subsection-title'),
                html.Div([
                    html.Div(cluster_table, className='table-container'),
                    dcc.Graph(id='cluster-bar-situation1',
                              figure=create_cluster_bar_chart_for_time_of_reaction(cluster_dist_color),
                              className='graph')
                ], className='row-container')
            ], className='analysis-section'),
            html.H2("Ситуация 2: Анализ общего времени в движении и выполнения допустимой скорости",
                    className='section-title'),
            dcc.Tabs(id='situation2-tabs', className='tabs', children=[
                dcc.Tab(label='Анализ по всем данным', className='tab', selected_className='tab tab-selected',
                        children=[
                            html.Div([
                                html.Div([
                                    html.H3("Распределение времени", className='subsection-title'),
                                    html.Div([
                                        html.Div([
                                            html.Div([
                                                html.Div([
                                                    html.H4("Общее время в движении", className='card-title'),
                                                    html.P(f"{format_time(results[0]['время_в_пути'])}",
                                                           className='card-value')
                                                ], className='card metric-card-big'),
                                                html.Div([
                                                    html.H4("На зелёный сигнал", className='card-title'),
                                                    html.P(
                                                        f"{format_time(results[0]['время_на_зелёный'])} ({(results[0]['время_на_зелёный'] / results[0]['время_в_пути'] * 100) if results[0]['время_в_пути'] > 0 else 0:.2f}%)",
                                                        className='card-value')
                                                ], className='card metric-card'),
                                                html.Div([
                                                    html.H4("На жёлтый сигнал", className='card-title'),
                                                    html.P(
                                                        f"{format_time(results[0]['время_на_жёлтый'])} ({(results[0]['время_на_жёлтый'] / results[0]['время_в_пути'] * 100) if results[0]['время_в_пути'] > 0 else 0:.2f}%)",
                                                        className='card-value')
                                                ], className='card metric-card'),
                                                html.Div([
                                                    html.H4("На красный сигнал", className='card-title'),
                                                    html.P(
                                                        f"{format_time(results[0]['время_на_красный'])} ({(results[0]['время_на_красный'] / results[0]['время_в_пути'] * 100) if results[0]['время_в_пути'] > 0 else 0:.2f}%)",
                                                        className='card-value')
                                                ], className='card metric-card'),
                                            ], className='card-container'
                                            ),

                                            dcc.Graph(
                                                id='time-pie-overall',
                                                figure=create_time_pie_chart(
                                                    results[0]['время_на_зелёный'],
                                                    results[0]['время_на_жёлтый'],
                                                    results[0]['время_на_красный'],
                                                    "Распределение времени в движении с учетом сигнала"
                                                ),
                                                className='graph'
                                            )
                                        ], className='row-container')
                                    ]),
                                    html.H3("Процент исполнения скорости", className='subsection-title'),
                                    html.Div([
                                        html.Div([
                                            html.Div([
                                                html.H4("На всем маршруте", className='card-title'),
                                                html.P(f"{results[0]['средняя_скорость_общая']:.2f}%",
                                                       className='card-value')
                                            ], className='card metric-card-big'),
                                            html.Div([
                                                html.H4("При зелёном сигнале", className='card-title'),
                                                html.P(f"{results[0]['средняя_скорость_зелёный']:.2f}%",
                                                       className='card-value')
                                            ], className='card metric-card'),
                                            html.Div([
                                                html.H4("При жёлтом сигнале", className='card-title'),
                                                html.P(f"{results[0]['средняя_скорость_жёлтый']:.2f}%",
                                                       className='card-value')
                                            ], className='card metric-card'),
                                            html.Div([
                                                html.H4("При красном сигнале", className='card-title'),
                                                html.P(f"{results[0]['средняя_скорость_красный']:.2f}%",
                                                       className='card-value')
                                            ], className='card metric-card'),
                                            html.Div([
                                                html.H4("Средняя разница допустимой и фактической скоростей",
                                                        className='card-title'),
                                                html.P(f"{abs(results[0]['средняя_разность_скоростей']):.2f}",
                                                       className='card-value')
                                            ], className='card metric-card-big'),
                                        ], className='card-container'

                                        ),
                                        dcc.Graph(
                                            id='speed-bar-overall',
                                            figure=create_speed_bar_chart(
                                                results[0]['средняя_скорость_зелёный'],
                                                results[0]['средняя_скорость_жёлтый'],
                                                results[0]['средняя_скорость_красный'],
                                                "Процент исполнения скорости с учетом сигнала"
                                            ),
                                            className='graph'
                                        ),
                                    ], className='row-container'),
                                    html.H3("Распределение коэффициента реализации скорости по типам сигналов",
                                            className='subsection-title'),
                                    html.Div([
                                        dcc.Graph(id='green-overall',
                                                  figure=create_plotly_histogram(green_speeds_norm, 'Зелёный сигнал','#007d34'),
                                                  className='graph graph-inline'),
                                        dcc.Graph(id='yellow-overall',
                                                  figure=create_plotly_histogram(yellow_speeds_norm, 'Жёлтый сигнал','gold'),
                                                  className='graph graph-inline'),
                                        dcc.Graph(id='red-overall',
                                                  figure=create_plotly_histogram(red_speeds_norm, 'Красный сигнал','red'),
                                                  className='graph graph-inline'),
                                    ], className='row-container graphs-row')
                                ], className='tab-content')
                            ]),
                        ]),
                dcc.Tab(label='Анализ по данным, где имеется цель', className='tab',
                        selected_className='tab tab-selected', children=[
                        html.Div([
                            html.H3("Распределение времени", className='subsection-title'),
                            html.Div([
                                html.Div([
                                    html.Div([
                                        html.Div([
                                            html.H4("Общее время в движении", className='card-title'),
                                            html.P(f"{format_time(results[0]['время_в_пути_с_целью'])}",
                                                   className='card-value')
                                        ], className='card metric-card-big'),
                                        html.Div([
                                            html.H4("На зелёный сигнал", className='card-title'),
                                            html.P(
                                                f"{format_time(results[0]['время_на_зелёный_с_целью'])} ({(results[0]['время_на_зелёный_с_целью'] / results[0]['время_в_пути_с_целью'] * 100) if results[0]['время_в_пути_с_целью'] > 0 else 0:.2f}%)",
                                                className='card-value')
                                        ], className='card metric-card'),
                                        html.Div([
                                            html.H4("На жёлтый сигнал", className='card-title'),
                                            html.P(
                                                f"{format_time(results[0]['время_на_жёлтый_с_целью'])} ({(results[0]['время_на_жёлтый_с_целью'] / results[0]['время_в_пути_с_целью'] * 100) if results[0]['время_в_пути_с_целью'] > 0 else 0:.2f}%)",
                                                className='card-value')
                                        ], className='card metric-card'),
                                        html.Div([
                                            html.H4("На красный сигнал", className='card-title'),
                                            html.P(
                                                f"{format_time(results[0]['время_на_красный_с_целью'])} ({(results[0]['время_на_красный_с_целью'] / results[0]['время_в_пути_с_целью'] * 100) if results[0]['время_в_пути_с_целью'] > 0 else 0:.2f}%)",
                                                className='card-value')
                                        ], className='card metric-card'),
                                    ], className='card-container'
                                    ),

                                    dcc.Graph(
                                        id='time-pie-overall',
                                        figure=create_time_pie_chart(
                                            results[0]['время_на_зелёный_с_целью'],
                                            results[0]['время_на_жёлтый_с_целью'],
                                            results[0]['время_на_красный_с_целью'],
                                            "Распределение времени в движении с учетом сигнала"
                                        ),
                                        className='graph'
                                    )
                                ], className='row-container')
                            ]),
                            html.H3("Процент исполнения скорости", className='subsection-title'),
                            html.Div([
                                html.Div([
                                    html.Div([
                                        html.H4("На всем маршруте", className='card-title'),
                                        html.P(f"{results[0]['средняя_скорость_общая_с_целью']:.2f}%",
                                               className='card-value')
                                    ], className='card metric-card-big'),
                                    html.Div([
                                        html.H4("При зелёном сигнале", className='card-title'),
                                        html.P(f"{results[0]['средняя_скорость_зелёный_с_целью']:.2f}%",
                                               className='card-value')
                                    ], className='card metric-card'),
                                    html.Div([
                                        html.H4("При жёлтом сигнале", className='card-title'),
                                        html.P(f"{results[0]['средняя_скорость_жёлтый_с_целью']:.2f}%",
                                               className='card-value')
                                    ], className='card metric-card'),
                                    html.Div([
                                        html.H4("При красном сигнале", className='card-title'),
                                        html.P(f"{results[0]['средняя_скорость_красный_с_целью']:.2f}%",
                                               className='card-value')
                                    ], className='card metric-card'),
                                    html.Div([
                                        html.H4("Средняя разница допустимой и фактической скоростей",
                                                className='card-title'),
                                        html.P(f"{abs(results[0]['средняя_разность_скоростей_с_целью']):.2f}",
                                               className='card-value')
                                    ], className='card metric-card-big'),
                                ], className='card-container'

                                ),
                                dcc.Graph(
                                    id='speed-bar-overall',
                                    figure=create_speed_bar_chart(
                                        results[0]['средняя_скорость_зелёный_с_целью'],
                                        results[0]['средняя_скорость_жёлтый_с_целью'],
                                        results[0]['средняя_скорость_красный_с_целью'],
                                        "Процент исполнения скорости с учетом сигнала"
                                    ),
                                    className='graph'
                                ),
                            ], className='row-container'),

                            html.H3("Распределение коэффициента реализации скорости по типам сигналов",
                                    className='subsection-title'),
                            html.Div([
                                dcc.Graph(id='green-overall',
                                          figure=create_plotly_histogram(green_speeds_to_point_norm, 'Зелёный сигнал', '#007d34'),
                                          className='graph graph-inline'),
                                dcc.Graph(id='yellow-overall',
                                          figure=create_plotly_histogram(yellow_speeds_to_point_norm, 'Жёлтый сигнал','gold'),
                                          className='graph graph-inline'),
                                dcc.Graph(id='red-overall',
                                          figure=create_plotly_histogram(red_speeds_to_point_norm, 'Красный сигнал','red'),
                                          className='graph graph-inline'),
                            ], className='row-container')
                        ], className='tab-content'),
                    ]),
            ]),
            html.H2("Ситуация 3: Анализ средней скорости на участке", className='section-title'),
            html.Div([
                html.Div([
                    html.H4("Средняя скорость на участке", className='card-title'),
                    html.P(f"{speed_text}", className='card-value')
                ], className='card metric-card'),

                html.Div(table, className='table-container'
                         ),
                dcc.Graph(
                    id='cluster-bar',
                    figure=create_cluster_bar_chart_for_speed(df_clusters_display),
                    className='graph'
                )
            ], className='row-container'),

            dcc.Graph(id='average-speed-graph', figure=fig, className='graph')
        ], className='analysis-section')
    else:
        return html.Div([
            html.Label("Выберите диапазон координат:", className='slider-label'),
            dcc.RangeSlider(
                id='coord-slider',
                min=coord_min,
                max=coord_max,
                step=0.1,
                value=coord_range,
                marks={i: str(i) for i in
                       range(int(coord_min), int(coord_max) + 1, max(1, int((coord_max - coord_min) / 10)))},
                className='range-slider',
                tooltip={"placement": "bottom", "always_visible": False}
            ),
            html.H2("Ситуация 1: Анализ времени реагирования", className='section-title'),
            html.Div([
                html.H3("Не достаточно данных для анализа.", className='info-text')
            ], className='analysis-section'),
            html.H2("Ситуация 2: Анализ общего времени в движении и выполнения допустимой скорости",
                    className='section-title'),
            dcc.Tabs(id='situation2-tabs', className='tabs', children=[
                dcc.Tab(label='Анализ по всем данным', className='tab', selected_className='tab tab-selected',
                        children=[
                            html.Div([
                                html.Div([
                                    html.H3("Распределение времени", className='subsection-title'),
                                    html.Div([
                                        html.Div([
                                            html.Div([
                                                html.Div([
                                                    html.H4("Общее время в движении", className='card-title'),
                                                    html.P(f"{format_time(results[0]['время_в_пути'])}",
                                                           className='card-value')
                                                ], className='card metric-card-big'),
                                                html.Div([
                                                    html.H4("На зелёный сигнал", className='card-title'),
                                                    html.P(
                                                        f"{format_time(results[0]['время_на_зелёный'])} ({(results[0]['время_на_зелёный'] / results[0]['время_в_пути'] * 100) if results[0]['время_в_пути'] > 0 else 0:.2f}%)",
                                                        className='card-value')
                                                ], className='card metric-card'),
                                                html.Div([
                                                    html.H4("На жёлтый сигнал", className='card-title'),
                                                    html.P(
                                                        f"{format_time(results[0]['время_на_жёлтый'])} ({(results[0]['время_на_жёлтый'] / results[0]['время_в_пути'] * 100) if results[0]['время_в_пути'] > 0 else 0:.2f}%)",
                                                        className='card-value')
                                                ], className='card metric-card'),
                                                html.Div([
                                                    html.H4("На красный сигнал", className='card-title'),
                                                    html.P(
                                                        f"{format_time(results[0]['время_на_красный'])} ({(results[0]['время_на_красный'] / results[0]['время_в_пути'] * 100) if results[0]['время_в_пути'] > 0 else 0:.2f}%)",
                                                        className='card-value')
                                                ], className='card metric-card'),
                                            ], className='card-container'
                                            ),

                                            dcc.Graph(
                                                id='time-pie-overall',
                                                figure=create_time_pie_chart(
                                                    results[0]['время_на_зелёный'],
                                                    results[0]['время_на_жёлтый'],
                                                    results[0]['время_на_красный'],
                                                    "Распределение времени в движении с учетом сигнала"
                                                ),
                                                className='graph'
                                            )
                                        ], className='row-container')
                                    ]),
                                    html.H3("Процент исполнения скорости", className='subsection-title'),
                                    html.Div([
                                        html.Div([
                                            html.Div([
                                                html.H4("На всем маршруте", className='card-title'),
                                                html.P(f"{results[0]['средняя_скорость_общая']:.2f}%",
                                                       className='card-value')
                                            ], className='card metric-card-big'),
                                            html.Div([
                                                html.H4("При зелёном сигнале", className='card-title'),
                                                html.P(f"{results[0]['средняя_скорость_зелёный']:.2f}%",
                                                       className='card-value')
                                            ], className='card metric-card'),
                                            html.Div([
                                                html.H4("При жёлтом сигнале", className='card-title'),
                                                html.P(f"{results[0]['средняя_скорость_жёлтый']:.2f}%",
                                                       className='card-value')
                                            ], className='card metric-card'),
                                            html.Div([
                                                html.H4("При красном сигнале", className='card-title'),
                                                html.P(f"{results[0]['средняя_скорость_красный']:.2f}%",
                                                       className='card-value')
                                            ], className='card metric-card'),
                                            html.Div([
                                                html.H4("Средняя разница допустимой и фактической скоростей",
                                                        className='card-title'),
                                                html.P(f"{abs(results[0]['средняя_разность_скоростей']):.2f}",
                                                       className='card-value')
                                            ], className='card metric-card-big'),
                                        ], className='card-container'

                                        ),
                                        dcc.Graph(
                                            id='speed-bar-overall',
                                            figure=create_speed_bar_chart(
                                                results[0]['средняя_скорость_зелёный'],
                                                results[0]['средняя_скорость_жёлтый'],
                                                results[0]['средняя_скорость_красный'],
                                                "Процент исполнения скорости с учетом сигнала"
                                            ),
                                            className='graph'
                                        ),
                                    ], className='row-container'),
                                    html.H3("Распределение коэффициента реализации скорости по типам сигналов",
                                            className='subsection-title'),
                                    html.Div([
                                        dcc.Graph(id='green-overall',
                                                  figure=create_plotly_histogram(green_speeds_norm, 'Зелёный сигнал',
                                                                                 '#007d34'),
                                                  className='graph graph-inline'),
                                        dcc.Graph(id='yellow-overall',
                                                  figure=create_plotly_histogram(yellow_speeds_norm, 'Жёлтый сигнал',
                                                                                 'gold'),
                                                  className='graph graph-inline'),
                                        dcc.Graph(id='red-overall',
                                                  figure=create_plotly_histogram(red_speeds_norm, 'Красный сигнал',
                                                                                 'red'),
                                                  className='graph graph-inline'),
                                    ], className='row-container graphs-row')
                                ], className='tab-content')
                            ]),
                        ]),
                dcc.Tab(label='Анализ по данным, где имеется цель', className='tab',
                        selected_className='tab tab-selected', children=[
                        html.Div([
                            html.H3("Распределение времени", className='subsection-title'),
                            html.Div([
                                html.Div([
                                    html.Div([
                                        html.Div([
                                            html.H4("Общее время в движении", className='card-title'),
                                            html.P(f"{format_time(results[0]['время_в_пути_с_целью'])}",
                                                   className='card-value')
                                        ], className='card metric-card-big'),
                                        html.Div([
                                            html.H4("На зелёный сигнал", className='card-title'),
                                            html.P(
                                                f"{format_time(results[0]['время_на_зелёный_с_целью'])} ({(results[0]['время_на_зелёный_с_целью'] / results[0]['время_в_пути_с_целью'] * 100) if results[0]['время_в_пути_с_целью'] > 0 else 0:.2f}%)",
                                                className='card-value')
                                        ], className='card metric-card'),
                                        html.Div([
                                            html.H4("На жёлтый сигнал", className='card-title'),
                                            html.P(
                                                f"{format_time(results[0]['время_на_жёлтый_с_целью'])} ({(results[0]['время_на_жёлтый_с_целью'] / results[0]['время_в_пути_с_целью'] * 100) if results[0]['время_в_пути_с_целью'] > 0 else 0:.2f}%)",
                                                className='card-value')
                                        ], className='card metric-card'),
                                        html.Div([
                                            html.H4("На красный сигнал", className='card-title'),
                                            html.P(
                                                f"{format_time(results[0]['время_на_красный_с_целью'])} ({(results[0]['время_на_красный_с_целью'] / results[0]['время_в_пути_с_целью'] * 100) if results[0]['время_в_пути_с_целью'] > 0 else 0:.2f}%)",
                                                className='card-value')
                                        ], className='card metric-card'),
                                    ], className='card-container'
                                    ),

                                    dcc.Graph(
                                        id='time-pie-overall',
                                        figure=create_time_pie_chart(
                                            results[0]['время_на_зелёный_с_целью'],
                                            results[0]['время_на_жёлтый_с_целью'],
                                            results[0]['время_на_красный_с_целью'],
                                            "Распределение времени в движении с учетом сигнала"
                                        ),
                                        className='graph'
                                    )
                                ], className='row-container')
                            ]),
                            html.H3("Процент исполнения скорости", className='subsection-title'),
                            html.Div([
                                html.Div([
                                    html.Div([
                                        html.H4("На всем маршруте", className='card-title'),
                                        html.P(f"{results[0]['средняя_скорость_общая_с_целью']:.2f}%",
                                               className='card-value')
                                    ], className='card metric-card-big'),
                                    html.Div([
                                        html.H4("При зелёном сигнале", className='card-title'),
                                        html.P(f"{results[0]['средняя_скорость_зелёный_с_целью']:.2f}%",
                                               className='card-value')
                                    ], className='card metric-card'),
                                    html.Div([
                                        html.H4("При жёлтом сигнале", className='card-title'),
                                        html.P(f"{results[0]['средняя_скорость_жёлтый_с_целью']:.2f}%",
                                               className='card-value')
                                    ], className='card metric-card'),
                                    html.Div([
                                        html.H4("При красном сигнале", className='card-title'),
                                        html.P(f"{results[0]['средняя_скорость_красный_с_целью']:.2f}%",
                                               className='card-value')
                                    ], className='card metric-card'),
                                    html.Div([
                                        html.H4("Средняя разница допустимой и фактической скоростей",
                                                className='card-title'),
                                        html.P(f"{abs(results[0]['средняя_разность_скоростей_с_целью']):.2f}",
                                               className='card-value')
                                    ], className='card metric-card-big'),
                                ], className='card-container'

                                ),
                                dcc.Graph(
                                    id='speed-bar-overall',
                                    figure=create_speed_bar_chart(
                                        results[0]['средняя_скорость_зелёный_с_целью'],
                                        results[0]['средняя_скорость_жёлтый_с_целью'],
                                        results[0]['средняя_скорость_красный_с_целью'],
                                        "Процент исполнения скорости с учетом сигнала"
                                    ),
                                    className='graph'
                                ),
                            ], className='row-container'),

                            html.H3("Распределение коэффициента реализации скорости по типам сигналов",
                                    className='subsection-title'),
                            html.Div([
                                dcc.Graph(id='green-overall',
                                          figure=create_plotly_histogram(green_speeds_to_point_norm, 'Зелёный сигнал',
                                                                         '#007d34'),
                                          className='graph graph-inline'),
                                dcc.Graph(id='yellow-overall',
                                          figure=create_plotly_histogram(yellow_speeds_to_point_norm, 'Жёлтый сигнал',
                                                                         'gold'),
                                          className='graph graph-inline'),
                                dcc.Graph(id='red-overall',
                                          figure=create_plotly_histogram(red_speeds_to_point_norm, 'Красный сигнал',
                                                                         'red'),
                                          className='graph graph-inline'),
                            ], className='row-container')
                        ], className='tab-content'),
                    ]),
            ]),
            html.H2("Ситуация 3: Анализ средней скорости на участке", className='section-title'),
            html.Div([
                html.Div([
                    html.H4("Средняя скорость на участке", className='card-title'),
                    html.P(f"{speed_text}", className='card-value')
                ], className='card metric-card'),

                html.Div(table, className='table-container'
                         ),
                dcc.Graph(
                    id='cluster-bar',
                    figure=create_cluster_bar_chart_for_speed(df_clusters_display),
                    className='graph'
                )
            ], className='row-container'),

            dcc.Graph(id='average-speed-graph', figure=fig, className='graph')
        ], className='analysis-section')


if __name__ == '__main__':
    app.run(debug=True)
