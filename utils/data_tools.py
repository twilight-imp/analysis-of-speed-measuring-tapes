import pandas as pd
import os


def filenameload(filename):
    filename = os.path.splitext(filename)[0]
    splited_file = filename.split("_")
    date = pd.to_datetime(splited_file[0], format='%Y%m%d')
    seria = splited_file[1]
    route_number = int(splited_file[2])
    wagon_number = int(splited_file[-1])
    return date, seria, route_number, wagon_number


def add_info_about_train(file_path, df, summary_file):
    filename = os.path.basename(file_path)
    date, seria, route, wagon = filenameload(filename)
    match = summary_file[
        (summary_file['Дата'] == date) &
        (summary_file['Серия'] == seria) &
        (summary_file['№ маршрута'] == route) &
        (summary_file['Вагонов'] == wagon)
        ]
    if not match.empty:
        route_name = match.iloc[0]['Поездо-участок']
        id = match.iloc[0]['ID']
        df['Поездо-участок'] = route_name
        df['№ маршрута'] = route
        df['ID поездки'] = id
        df['Дата'] = date
        df['Серия'] = seria

def parse_date_in_summary(value):
    if isinstance(value, pd.Timestamp):
        return value
    if isinstance(value, (int, float)):
        try:
            return pd.to_datetime(str(int(value)), format='%Y%m%d')
        except:
            return None
    if isinstance(value, str):
        value = value.strip()
        if '-' in value:
            value = value.split('-')[0].strip()
        try:
            return pd.to_datetime(value, format='%Y%m%d')
        except:
            return None
    return None

def format_time(seconds):
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def get_coord_range(df):
    df_temp = df.copy()
    df_temp['Координата'] = df_temp['Координата'].astype(str).str.replace(',', '.').str.strip()
    df_temp['Координата'] = pd.to_numeric(df_temp['Координата'], errors='coerce')
    coord_min = df_temp['Координата'].min()
    coord_max = df_temp['Координата'].max()

    return coord_min, coord_max
