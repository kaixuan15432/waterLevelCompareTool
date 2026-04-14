#!/usr/bin/env python3
import sys
import os
os.environ['MPLBACKEND'] = 'Agg'

import urllib.request
import json
from datetime import datetime, timedelta
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np

API_BASE = "https://insightsdata.api.sfwmd.gov/v1/insights-data/cont/data"

def read_irma_stations(bp_file):
    stations = []
    with open(bp_file, 'r') as f:
        lines = f.readlines()
        for line in lines[2:11]:
            line = line.strip()
            if '#' in line:
                hash_idx = line.index('#')
                left_part = line[:hash_idx].strip()
                right_part = line[hash_idx+1:].strip()
                left_parts = left_part.split()
                right_parts = right_part.split()
                station_name = right_parts[0] if right_parts else ''
                api_id = right_parts[1] if len(right_parts) > 1 else ''
            else:
                continue
            if station_name and api_id:
                stations.append({'name': station_name, 'api_id': api_id})
    return stations

def read_compare_file(compare_file, num_stations, start_col=0):
    data = []
    with open(compare_file, 'r') as f:
        for line in f:
            parts = line.strip().split()
            total_cols = num_stations + 1
            if len(parts) >= total_cols:
                timestamp = float(parts[0])
                start_idx = 1 + start_col
                end_idx = start_idx + num_stations
                values = [float(x) for x in parts[start_idx:end_idx]]
                data.append((timestamp, values))
    return data

def fetch_api_data(api_id):
    url = f"{API_BASE}?timeseriesIds={api_id}&reportType=timeseries&format=plot&period=1week"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode('utf-8'))
            return data
    except Exception as e:
        print(f"  Error fetching API data for {api_id}: {e}")
        return None

def parse_api_data(api_data):
    if not api_data or 'timeseries' not in api_data:
        return []
    
    records = []
    timeseries = api_data.get('timeseries', [])
    if not timeseries:
        return []
    
    for item in timeseries[0].get('values', []):
        try:
            x = item.get('x', 0)
            y = item.get('y', 0)
            if x and y is not None:
                dt = datetime.utcfromtimestamp(x / 1000)
                val = float(y) * 0.3048
                records.append((dt, val))
        except:
            continue
    
    return sorted(records, key=lambda x: x[0])

def convert_to_hourly(data):
    hourly_data = {}
    for record in data:
        dt, val = record
        hour_key = dt.replace(minute=0, second=0, microsecond=0)
        if hour_key not in hourly_data:
            hourly_data[hour_key] = []
        hourly_data[hour_key].append(val)
    
    result = []
    for hour in sorted(hourly_data.keys()):
        values = hourly_data[hour]
        avg_val = np.mean(values)
        result.append((hour, avg_val))
    return result

def calculate_mae(model_values, obs_values):
    if len(model_values) != len(obs_values):
        min_len = min(len(model_values), len(obs_values))
        model_values = model_values[:min_len]
        obs_values = obs_values[:min_len]
    
    if not model_values or not obs_values:
        return None
    
    return np.mean(np.abs(np.array(model_values) - np.array(obs_values)))

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 compare_irma.py <compare_filename> [start_date]")
        print("  start_date: YYYYMMDD format (optional, defaults to 7 days before today)")
        sys.exit(1)
    
    compare_file = sys.argv[1]
    bp_file = "Irma_elev.bp"
    
    if len(sys.argv) >= 3:
        start_date_str = sys.argv[2]
        start_date = datetime.strptime(start_date_str, "%Y%m%d")
    else:
        today = datetime.now()
        start_date = today - timedelta(days=7)
    
    print(f"Using start date: {start_date.strftime('%Y-%m-%d')}")
    
    stations = read_irma_stations(bp_file)
    print(f"Stations: {stations}")
    
    num_old_stations = 12
    num_new_stations = len(stations)
    
    compare_data = read_compare_file(compare_file, num_new_stations, start_col=num_old_stations)
    print(f"Compare data rows: {len(compare_data)}")
    
    if not compare_data:
        print("No data in compare file")
        return
    
    first_ts = compare_data[0][0]
    last_ts = compare_data[-1][0]
    
    base_date = datetime(start_date.year, start_date.month, start_date.day, 0, 0, 0)
    start_dt = base_date + timedelta(seconds=first_ts)
    end_dt = base_date + timedelta(seconds=last_ts)
    
    print(f"First ts: {first_ts}, Last ts: {last_ts}")
    print(f"Start datetime: {start_dt}, End datetime: {end_dt}")
    
    api_data = {}
    for station in stations:
        print(f"Fetching API data for station {station['name']} ({station['api_id']})...")
        raw_data = fetch_api_data(station['api_id'])
        hourly_data = convert_to_hourly(parse_api_data(raw_data))
        api_data[station['name']] = hourly_data
        print(f"  Records: {len(hourly_data)}")
    
    compare_hourly = {}
    for ts, values in compare_data:
        dt = base_date + timedelta(seconds=ts)
        hour_dt = dt.replace(minute=0, second=0)
        if hour_dt not in compare_hourly:
            compare_hourly[hour_dt] = values
    
    output_dir = "comparison_plots_irma"
    os.makedirs(output_dir, exist_ok=True)
    
    for i, station in enumerate(stations):
        fig, ax = plt.subplots(figsize=(12, 6))
        
        model_times = sorted(compare_hourly.keys())
        model_values = [compare_hourly[t][i] for t in model_times]
        ax.plot(model_times, model_values, 'b-', label='Model', linewidth=1.5)
        
        mae_value = None
        station_name = station['name']
        
        if station_name in api_data and api_data[station_name]:
            obs_times = [t for t, v in api_data[station_name]]
            obs_values = [v for t, v in api_data[station_name]]
            ax.plot(obs_times, obs_values, 'r-', label='Observed', linewidth=1.5)
            
            obs_dict = {t: v for t, v in api_data[station_name]}
            model_at_obs = [compare_hourly.get(t, [None]*len(stations))[i] for t in obs_times if t in compare_hourly]
            obs_filtered = [obs_dict[t] for t in obs_times if t in compare_hourly]
            if model_at_obs and obs_filtered:
                mae_value = calculate_mae(model_at_obs, obs_filtered)
        
        title = f'{station_name} - Model vs Observed'
        if mae_value is not None:
            title += f' (MAE: {mae_value:.3f} m)'
        
        ax.set_xlabel('Time')
        ax.set_ylabel('Water Level (m)')
        ax.set_title(title)
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        ax.xaxis.set_major_locator(mdates.DayLocator())
        ax.legend()
        ax.grid(True, alpha=0.3)
        plt.xticks(rotation=45)
        plt.tight_layout()
        
        output_path = os.path.join(output_dir, f"station_{station_name}.jpg")
        plt.savefig(output_path, dpi=150)
        plt.close()
        print(f"Saved: {output_path}")
    
    print("All plots generated!")

if __name__ == "__main__":
    main()
