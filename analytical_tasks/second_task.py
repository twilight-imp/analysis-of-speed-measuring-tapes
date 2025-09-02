import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import timedelta

points = [1000, 800, 500, 200, 50]

def analyze_speed_overall(df):
    prev_time = None
    prev_index = None
    way_time = timedelta(0)
    time_gyr = [timedelta(0)] * 3
    way_speed = []
    speed_diffs = []

    for idx, row in df.iterrows():
        fact_speed = row['Факт. скорость']
        dop_speed = row['Допуст. скорость']
        time = row['Время']
        signal = row['Светофор']

        if dop_speed > 0:
            speed_diffs.append(fact_speed - dop_speed)

        if prev_time is not None and idx == prev_index + 1:
            adding_time = time - prev_time
            way_time += adding_time

            if signal == 'зелёный (АЛСН)':
                time_gyr[0] += adding_time
            elif signal == 'жёлтый (АЛСН)':
                time_gyr[1] += adding_time
            elif signal == 'красный-жёлтый':
                time_gyr[2] += adding_time

        prev_time = time
        prev_index = idx
        if dop_speed == 0:
            continue
        else:
            way_speed.append((fact_speed / dop_speed * 100, signal))

    green_speeds = [speed for speed, signal in way_speed if signal == 'зелёный (АЛСН)']
    yellow_speeds = [speed for speed, signal in way_speed if signal == 'жёлтый (АЛСН)']
    red_speeds = [speed for speed, signal in way_speed if signal == 'красный-жёлтый']

    overall_speed_percent = np.mean([speed for speed, _ in way_speed]) if way_speed else 0
    green_speed_avg = np.mean(green_speeds) if green_speeds else 0
    yellow_speed_avg = np.mean(yellow_speeds) if yellow_speeds else 0
    red_speed_avg = np.mean(red_speeds) if red_speeds else 0
    mean_speed_diff = np.mean(speed_diffs) if speed_diffs else 0

    return {
        'way_time': way_time,
        'time_gyr': time_gyr,
        'overall_speed_percent': overall_speed_percent,
        'green_speed_avg': green_speed_avg,
        'yellow_speed_avg': yellow_speed_avg,
        'red_speed_avg': red_speed_avg,
        'green_speeds': green_speeds,
        'yellow_speeds': yellow_speeds,
        'red_speeds': red_speeds,
        'mean_speed_diff': round(mean_speed_diff, 2)
    }

def analyze_speed_at_control_points(df):
    speed_by_point = []
    current_pass = []
    prev_distance = None
    prev_time = None
    prev_index = None
    way_time = timedelta(0)
    time_gyr = [timedelta(0)] * 3
    speed_diffs = []

    for idx, row in df.iterrows():
        dist = row['Расст. до цели']
        signal = row['Светофор']
        time = row['Время']
        fact_speed = row['Факт. скорость']
        dop_speed = row['Допуст. скорость']


        if dop_speed > 0:
            speed_diffs.append(fact_speed - dop_speed)

        if prev_time is not None and idx == prev_index + 1:
            adding_time = time - prev_time
            way_time += adding_time

            if signal == 'зелёный (АЛСН)':
                time_gyr[0] += adding_time
            elif signal == 'жёлтый (АЛСН)':
                time_gyr[1] += adding_time
            elif signal == 'красный-жёлтый':
                time_gyr[2] += adding_time

        prev_time = time
        prev_index = idx

        if prev_distance is not None and dist > prev_distance:
            process_pass(current_pass, speed_by_point)
            current_pass = []

        current_pass.append(row)
        prev_distance = dist

    if current_pass:
        process_pass(current_pass, speed_by_point)

    green_speeds = [s for s, sig in speed_by_point if sig == 'зелёный (АЛСН)']
    yellow_speeds = [s for s, sig in speed_by_point if sig == 'жёлтый (АЛСН)']
    red_speeds = [s for s, sig in speed_by_point if sig == 'красный-жёлтый']

    overall_speed_percent = np.mean([s for s, _ in speed_by_point]) if speed_by_point else 0
    green_avg = np.mean(green_speeds) if green_speeds else 0
    yellow_avg = np.mean(yellow_speeds) if yellow_speeds else 0
    red_avg = np.mean(red_speeds) if red_speeds else 0
    mean_speed_diff = np.mean(speed_diffs) if speed_diffs else 0

    return {
        'way_time': way_time,
        'time_gyr': time_gyr,
        'overall_speed_percent': overall_speed_percent,
        'green_speed_avg': green_avg,
        'yellow_speed_avg': yellow_avg,
        'red_speed_avg': red_avg,
        'green_speeds': green_speeds,
        'yellow_speeds': yellow_speeds,
        'red_speeds': red_speeds,
        'mean_speed_diff': round(mean_speed_diff, 2)
    }


def process_pass(pass_rows, speed_by_point):
    if not pass_rows:
        return

    pass_df = pd.DataFrame(pass_rows)
    max_dist = pass_df['Расст. до цели'].max()
    available_points = [p for p in points if max_dist >= p]

    for point in available_points:
        pass_df['Отклонение от точки'] = (pass_df['Расст. до цели'] - point).abs()
        nearest_idx = pass_df['Отклонение от точки'].idxmin()
        row = pass_df.loc[nearest_idx]

        if row['Допуст. скорость'] > 0:
            percent_speed = (row['Факт. скорость'] / row['Допуст. скорость']) * 100
            signal = row['Светофор']
            speed_by_point.append((percent_speed, signal))
        else:
            signal = row['Светофор']
            continue



def create_plotly_histogram(speeds, title, color):
    bins = np.linspace(0, 1, 11)
    counts, edges = np.histogram(speeds, bins=bins)
    df = pd.DataFrame({
        'Интервал': [f"{edges[i]:.2f}–{edges[i + 1]:.2f}" for i in range(len(edges) - 1)],
        'Количество': counts
    })
    max_idx = np.argmax(counts)
    max_range = f"{edges[max_idx]:.2f}–{edges[max_idx + 1]:.2f}"
    fig = px.bar(df, x='Интервал', y='Количество', title=title, color_discrete_sequence=[color])
    fig.update_layout(
        font=dict(family="Verdana, sans-serif", size=14, color="#1b4358"),
        title_font=dict(family="Verdana, sans-serif", size=16, color="#1b4358"),
        xaxis=dict(title_font=dict(family="Verdana, sans-serif", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana, sans-serif", size=12, color="#1b4358")),
        yaxis=dict(title_font=dict(family="Verdana, sans-serif", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana, sans-serif", size=12, color="#1b4358")),
    )
    fig.add_annotation(x=df['Интервал'][max_idx], y=counts[max_idx], text=f"Макс: {max_range}", showarrow=True)
    return fig

def create_time_pie_chart(green_time, yellow_time, red_time, title):
    labels = ['Зелёный', 'Жёлтый', 'Красный']
    values = [green_time, yellow_time, red_time]
    colors = ['#007d34', '#FFC107', '#D32F2F']
    fig = go.Figure(data=[go.Pie(labels=labels, values=values, marker=dict(colors=colors), textinfo='percent+label')])
    fig.update_layout(
        title=title,
        title_font=dict(family="Verdana", size=16, color="#1b4358"),
        xaxis=dict(title_font=dict(family="Verdana", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana", size=12, color="#1b4358")),
        yaxis=dict(title_font=dict(family="Verdana", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana", size=12, color="#1b4358")),
        margin=dict(t=30, b=20, l=20, r=20),
        height=300
    )
    return fig

def create_speed_bar_chart(green_avg, yellow_avg, red_avg, title):
    fig = go.Figure(data=[
        go.Bar(name='Зелёный', x=['Зелёный'], y=[green_avg], marker_color='#007d34', width=0.3),
        go.Bar(name='Жёлтый', x=['Жёлтый'], y=[yellow_avg], marker_color='#FFC107', width=0.3),
        go.Bar(name='Красный', x=['Красный'], y=[red_avg], marker_color='#D32F2F', width=0.3)
    ])
    fig.update_layout(
        barmode='group',
        title=title,
        title_font=dict(family="Verdana", size=16, color="#1b4358"),
        xaxis=dict(title_font=dict(family="Verdana", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana", size=12, color="#1b4358")),
        yaxis=dict(title_font=dict(family="Verdana", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana", size=12, color="#1b4358")),
        xaxis_title="Тип сигнала",
        yaxis_title="Средняя скорость (%)",
        margin=dict(t=30, b=20, l=20, r=20),
        height=300
    )
    return fig