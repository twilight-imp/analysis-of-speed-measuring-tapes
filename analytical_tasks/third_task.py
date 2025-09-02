import pandas as pd
import plotly.express as px
import numpy as np
import plotly.graph_objects as go

def average_speed(df):
    if df is None or df.empty:
        return 0, pd.DataFrame(), {}

    df_sorted = df.sort_values(by='Координата')
    fragment = df_sorted

    fragment['Координата_до_десятых'] = fragment['Координата'].round(1)
    speed_by_coord = fragment.groupby('Координата_до_десятых')['Факт. скорость'].mean().reset_index()

    max_speed = fragment['Факт. скорость'].max()
    max_bin = int(np.ceil(max_speed / 10)) * 10
    bins = range(0, max_bin + 10, 10)

    speed_by_coord['Кластер'] = pd.cut(speed_by_coord['Факт. скорость'], bins=bins, right=False)
    clustered_counts = speed_by_coord['Кластер'].value_counts().sort_index()
    clustered_percent = clustered_counts / clustered_counts.sum() * 100

    average_speed_value = fragment['Факт. скорость'].mean()

    fig = px.line(speed_by_coord, x='Координата_до_десятых', y='Факт. скорость',
                  title="Кривая средней скорости на выбранном участке",
                  labels={'Координата_до_десятых': 'Координата', 'Факт. скорость': 'Средняя скорость (км/ч)'})

    fig.update_traces(line_color='#1b4358')
    fig.update_layout(
        font=dict(family="Verdana, sans-serif", size=14, color="#1b4358"),
        title_font=dict(family="Verdana, sans-serif", size=16, color="#1b4358"),
        xaxis=dict(title_font=dict(family="Verdana, sans-serif", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana, sans-serif", size=12, color="#1b4358")),
        yaxis=dict(title_font=dict(family="Verdana, sans-serif", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana, sans-serif", size=12, color="#1b4358")),
    )

    data = {
        'Интервал скорости (км/ч)': [str(interval) for interval in clustered_counts.index],
        'Количество точек': clustered_counts.values,
        'Доля (%)': clustered_percent.values.round(2)
    }
    df_clusters = pd.DataFrame(data)

    return average_speed_value, df_clusters, fig


def create_cluster_bar_chart_for_speed(df_clusters):
    if df_clusters.empty:
        return go.Figure(data=[]).update_layout(
            title="Нет данных для кластеров скоростей",
            title_font=dict(family="Verdana", size=16, color="#1b4358"),
            xaxis=dict(title_font=dict(family="Verdana", size=14, color="#1b4358"),
                       tickfont=dict(family="Verdana", size=12, color="#1b4358")),
            yaxis=dict(title_font=dict(family="Verdana", size=14, color="#1b4358"),
                       tickfont=dict(family="Verdana", size=12, color="#1b4358")),
            height=300
        )

    fig = go.Figure(data=[
        go.Bar(
            x=df_clusters['Интервал скорости (км/ч)'],
            y=df_clusters['Доля (%)'],
            marker_color='#1b4358'
        )
    ])
    fig.update_layout(
        title="Доля по интервалам скорости",
        font=dict(family="Verdana", size=14, color="#1b4358"),
        title_font=dict(family="Verdana", size=16, color="#1b4358"),
        xaxis=dict(title_font=dict(family="Verdana", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana", size=12, color="#1b4358")),
        yaxis=dict(range=[0, 100], title_font=dict(family="Verdana", size=14, color="#1b4358"),
                   tickfont=dict(family="Verdana", size=12, color="#1b4358")),
        xaxis_title="Интервал скорости (км/ч)",
        yaxis_title="Доля (%)",
        margin=dict(t=30, b=20, l=20, r=20),
        height=300
    )
    return fig