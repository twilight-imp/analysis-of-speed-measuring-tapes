from dash import html, dcc

def create_layout():
    return html.Div(className='container', children=[
    html.H1('Исследование скоростемерных лент движения поездов', className='header-title'),

    html.Div(className='card upload-card', children=[
        html.H2('Загрузка сводного файла', className='section-title'),
        dcc.Upload(
            id='upload-summary',
            children=html.Div('Перетащите или выберите сводный файл', className='upload-area'),
            multiple=False
        ),
        html.Div(id='summary-file-status', className='status-text')
    ]),

    html.Div(className='card upload-card', children=[
        html.H2('Загрузка данных поездов', className='section-title'),
        dcc.Upload(
            id='upload-data',
            children=html.Div('Перетащите или выберите файлы с данными', className='upload-area'),
            multiple=True,
            disabled=True
        ),
        html.Div(id='uploaded-files-list', className='file-list'),
        dcc.Loading(
            id='loading-files',
            type='circle',
            children=html.Div(id='loading-placeholder'),
            className='loading'
        ),
        dcc.Store(id='uploaded-files-store', data=[]),
        dcc.Store(id='loading-state', data={'is_loading': False}),
        dcc.Store(id='coord-range-store', data=[0, 1000]),
    ]),

    dcc.Loading(
        id='loading-analysis',
        color='#1b4358',
        type='circle',
        children=html.Div(id='analysis-content', className='card analysis-content'),
        className='loading-analysis'
    )
])

