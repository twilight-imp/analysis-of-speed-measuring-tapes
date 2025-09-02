import pandas as pd
import plotly.graph_objects as go

def analyze_time_of_reaction(df):
    prev_signal = None
    wait_run = False
    signal_time = None
    signal_type = None
    prev_id = None
    results = []

    for idx, row in df.iterrows():
        signal = row['Светофор']
        time = row['Время']
        speed = row['Факт. скорость']
        id = row['ID поездки']
        route_name = row['Поездо-участок']
        route = row['№ маршрута']

        if id != prev_id:
            wait_run = False
            signal_time = None
            signal_type = None
            prev_signal = None
            prev_id = id

        if signal == prev_signal and not wait_run:
            continue

        if not wait_run and prev_signal == "красный-жёлтый" and signal in ['жёлтый (АЛСН)', 'зелёный (АЛСН)'] and speed == 0:
            signal_time = time
            signal_type = signal
            wait_run = True

        if wait_run and speed > 0 and time > signal_time:
            move_time = time
            reaction_time = (move_time - signal_time).total_seconds()
            results.append({
                'ID поездки': id,
                '№ маршрута': route,
                'Поездо-участок': route_name,
                'Тип сигнала': signal_type,
                'Время сигнала': signal_time,
                'Время движения': move_time,
                'Реакция (сек.)': round(reaction_time, 2),
            })
            wait_run = False

        prev_signal = signal

    df_results = pd.DataFrame(results)
    return df_results


def time_statistics(df):
    bins = [0, 30, 50, 60, 80, 100, float('inf')]
    labels = ['<30', '30–50', '50–60', '60–80', '80–100', '100+']

    avg_reaction_by_train = (
        df.groupby('ID поездки')['Реакция (сек.)']
            .mean()
            .round(2)
            .reset_index(name='Средняя реакция')
    )
    avg_reaction_by_train = avg_reaction_by_train.merge(
        df[['ID поездки', '№ маршрута']].drop_duplicates(),
        on='ID поездки',
        how='left'
    )

    avg_reaction_by_train['Кластер'] = pd.cut(
        avg_reaction_by_train['Средняя реакция'],
        bins=bins,
        labels=labels,
        right=False
    )

    reaction_by_signal = (
        df.groupby(['ID поездки', 'Тип сигнала'])['Реакция (сек.)']
            .mean()
            .reset_index(name='Средняя реакция')
    )

    reaction_by_signal['Кластер'] = pd.cut(
        reaction_by_signal['Средняя реакция'],
        bins=bins,
        labels=labels,
        right=False
    )

    total_trains_by_color = reaction_by_signal.groupby('Тип сигнала')['ID поездки'].nunique()

    cluster_distribution = (
        avg_reaction_by_train['Кластер']
            .value_counts(normalize=True)
            .sort_index()
            .reset_index(name='Доля')
            .rename(columns={'index': 'Кластер'})
    )
    cluster_distribution['Доля'] = (cluster_distribution['Доля'] * 100).round(2)

    cluster_distribution_by_color = (
        reaction_by_signal.groupby(['Кластер', 'Тип сигнала'])['ID поездки']
            .nunique()
            .reset_index(name='Число уникальных поездов')
    )

    cluster_distribution_by_color['Всего поездов по цвету'] = cluster_distribution_by_color['Тип сигнала'].map(
        total_trains_by_color)

    cluster_distribution_by_color['Доля'] = (cluster_distribution_by_color['Число уникальных поездов'] / cluster_distribution_by_color['Всего поездов по цвету']) * 100

    cluster_distribution_by_color['Доля'] = cluster_distribution_by_color['Доля'].round(2)

    total_trains = avg_reaction_by_train.shape[0]
    avg_all = avg_reaction_by_train['Средняя реакция'].mean()

    return total_trains, round(avg_all, 2), df, cluster_distribution_by_color, reaction_by_signal, avg_reaction_by_train

def create_cluster_bar_chart_for_time_of_reaction(cluster_dist_color):
    if cluster_dist_color.empty:
        return go.Figure(data=[]).update_layout(
            title="Нет данных для кластеров по типам сигналов",
            font=dict(family="Verdana", size=14, color="#1b4358"),
            title_font=dict(family="Verdana", size=16, color="#1b4358"),
            xaxis=dict(title_font=dict(family="Verdana", size=14, color="#1b4358"),
                       tickfont=dict(family="Verdana", size=12, color="#1b4358")),
            yaxis=dict(title_font=dict(family="Verdana", size=14, color="#1b4358"),
                       tickfont=dict(family="Verdana", size=12, color="#1b4358")),

            height=300
        )

    cluster_dist_color = cluster_dist_color.copy()
    cluster_dist_color['Доля'] = pd.to_numeric(cluster_dist_color['Доля'], errors='coerce').fillna(0)

    clusters = cluster_dist_color['Кластер'].unique()

    green_shares = [
        cluster_dist_color[
            (cluster_dist_color['Кластер'] == c) &
            (cluster_dist_color['Тип сигнала'] == 'зелёный (АЛСН)')
            ]['Доля'].iloc[0] if c in cluster_dist_color[
            cluster_dist_color['Тип сигнала'] == 'зелёный (АЛСН)'
            ]['Кластер'].values else 0 for c in clusters
    ]
    yellow_shares = [
        cluster_dist_color[
            (cluster_dist_color['Кластер'] == c) &
            (cluster_dist_color['Тип сигнала'] == 'жёлтый (АЛСН)')
            ]['Доля'].iloc[0] if c in cluster_dist_color[
            cluster_dist_color['Тип сигнала'] == 'жёлтый (АЛСН)'
            ]['Кластер'].values else 0 for c in clusters
    ]

    fig = go.Figure(data=[
        go.Bar(name='Зелёный', x=clusters, y=green_shares, marker_color='#007d34'),
        go.Bar(name='Жёлтый', x=clusters, y=yellow_shares, marker_color='gold'),
    ])
    fig.update_layout(
        barmode='group',
        title="Доля поездов по кластерам и типам сигналов",
        font=dict(family="Verdana", size=14, color="#1b4358"),
        title_font=dict(family="Verdana", size=16, color="#1b4358"),
        xaxis=dict(title_font=dict(family="Verdana", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana", size=12, color="#1b4358")),
        yaxis=dict(range=[0, 100],
                   tickmode='linear',
                   dtick=10, title_font=dict(family="Verdana", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana", size=12, color="#1b4358")),

        xaxis_title="Кластер",
        yaxis_title="Доля (%)",
        margin=dict(t=30, b=20, l=20, r=20),
        height=300
    )
    return fig
