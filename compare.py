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
import numpy as np

def read_stations(bp_file):
    stations = []
    with open(bp_file, 'r') as f:
        lines = f.readlines()
        for line in lines[2:]:
            parts = line.strip().split()
            if len(parts) >= 5:
                stations.append(parts[-1])
    return stations

def read_compare_file(compare_file):
    data = []
    with open(compare_file, 'r') as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 13:
                timestamp = float(parts[0])
                values = [float(x) for x in parts[1:13]]
                data.append((timestamp, values))
    return data

def timestamp_to_datetime(timestamp, base_date):
    return base_date + timedelta(seconds=timestamp)

def fetch_noaa_data(station_id, start_date, end_date):
    url = 'https://tidesandcurrents.noaa.gov/api/datagetter'
    result = {'predictions': [], 'preliminary': []}
    
    # Fetch predictions
    params = {
        'station': station_id,
        'product': 'predictions',
        'datum': 'NAVD',
        'units': 'metric',
        'time_zone': 'gmt',
        'begin_date': start_date,
        'end_date': end_date,
        'format': 'json'
    }
    query = '&'.join(f'{k}={v}' for k, v in params.items())
    full_url = f'{url}?{query}'
    try:
        req = urllib.request.Request(full_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode('utf-8'))
            result['predictions'] = data.get('predictions', [])
    except Exception as e:
        print(f"  Error fetching predictions for station {station_id}: {e}")
    
    # Fetch water_level (observed/preliminary data)
    params = {
        'station': station_id,
        'product': 'water_level',
        'datum': 'NAVD',
        'units': 'metric',
        'time_zone': 'gmt',
        'begin_date': start_date,
        'end_date': end_date,
        'format': 'json'
    }
    query = '&'.join(f'{k}={v}' for k, v in params.items())
    full_url = f'{url}?{query}'
    try:
        req = urllib.request.Request(full_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode('utf-8'))
            result['preliminary'] = data.get('data', [])
    except Exception as e:
        print(f"  Error fetching water_level for station {station_id}: {e}")
    
    return result

def convert_to_hourly(data):
    hourly_data = {}
    for record in data:
        try:
            dt_str = record.get('t', '')
            val_str = record.get('v', '')
            if dt_str and val_str:
                dt = datetime.strptime(dt_str, '%Y-%m-%d %H:%M')
                val = float(val_str)
                hour_key = dt.replace(minute=0)
                if hour_key not in hourly_data:
                    hourly_data[hour_key] = []
                hourly_data[hour_key].append(val)
        except:
            continue
    
    result = []
    for hour in sorted(hourly_data.keys()):
        values = hourly_data[hour]
        avg_val = np.mean(values)
        result.append((hour, avg_val))
    return result

def convert_to_hourly_dict(data):
    if not data:
        return []
    return convert_to_hourly(data)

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
        print("Usage: python3 compare.py <compare_filename> [start_date]")
        print("  start_date: YYYYMMDD format (optional, defaults to 7 days before today)")
        sys.exit(1)
    
    compare_file = sys.argv[1]
    bp_file = "Florida_1mv1.bp"
    
    # Parse optional start date or use default (7 days before today)
    if len(sys.argv) >= 3:
        start_date_str = sys.argv[2]
        start_date = datetime.strptime(start_date_str, "%Y%m%d")
    else:
        today = datetime.now()
        start_date = today - timedelta(days=7)
    
    print(f"Using start date: {start_date.strftime('%Y-%m-%d')}")
    
    compare_data = read_compare_file(compare_file)
    print(f"Compare data rows: {len(compare_data)}")
    
    stations = read_stations(bp_file)
    print(f"Stations: {stations}")
    print(f"Compare data rows: {len(compare_data)}")
    
    if not compare_data:
        print("No data in compare file")
        return
    
    first_ts = compare_data[0][0]
    last_ts = compare_data[-1][0]
    
    # Base date starts at 00:00 (timestamp 0 = 01:00, timestamp 3600 = 02:00, etc.)
    base_date = datetime(start_date.year, start_date.month, start_date.day, 0, 0, 0)
    start_dt = base_date + timedelta(seconds=first_ts)
    end_dt = base_date + timedelta(seconds=last_ts)
    
    start_date_str = start_dt.strftime("%Y%m%d")
    end_date_str = (end_dt + timedelta(days=1)).strftime("%Y%m%d")
    
    print(f"First ts: {first_ts}, Last ts: {last_ts}")
    print(f"Start datetime: {start_dt}, End datetime: {end_dt}")
    
    print(f"Date range: {start_date_str} to {end_date_str}")
    
    noaa_data = {}
    for station in stations:
        print(f"Fetching data for station {station}...")
        raw_data = fetch_noaa_data(station, start_date_str, end_date_str)
        noaa_data[station] = {
            'predictions': convert_to_hourly_dict(raw_data.get('predictions', [])),
            'preliminary': convert_to_hourly_dict(raw_data.get('preliminary', []))
        }
        print(f"  Predictions: {len(noaa_data[station]['predictions'])} hourly records")
        print(f"  Preliminary: {len(noaa_data[station]['preliminary'])} hourly records")
    
    compare_hourly = {}
    for ts, values in compare_data:
        dt = base_date + timedelta(seconds=ts)
        hour_dt = dt.replace(minute=0, second=0)
        if hour_dt not in compare_hourly:
            compare_hourly[hour_dt] = values
    
    output_dir = "comparison_plots"
    os.makedirs(output_dir, exist_ok=True)
    
    for i, station in enumerate(stations):
        fig, ax = plt.subplots(figsize=(12, 6))
        
        model_times = sorted(compare_hourly.keys())
        model_values = [compare_hourly[t][i] for t in model_times]
        ax.plot(model_times, model_values, 'b-', label='Model', linewidth=1.5)
        
        mae_value = None
        if station in noaa_data:
            if noaa_data[station]['predictions']:
                pred_times = [t for t, v in noaa_data[station]['predictions']]
                pred_values = [v for t, v in noaa_data[station]['predictions']]
                ax.plot(pred_times, pred_values, 'g-', label='Predictions', linewidth=1.5)
            
            if noaa_data[station]['preliminary']:
                prem_times = [t for t, v in noaa_data[station]['preliminary']]
                prem_values = [v for t, v in noaa_data[station]['preliminary']]
                ax.plot(prem_times, prem_values, 'r-', label='Preliminary', linewidth=1.5)
                
                # Calculate MAE between model and preliminary
                prem_dict = {t: v for t, v in noaa_data[station]['preliminary']}
                model_at_prem = [compare_hourly.get(t, [None]*12)[i] for t in prem_times if t in compare_hourly]
                prem_filtered = [prem_dict[t] for t in prem_times if t in compare_hourly]
                if model_at_prem and prem_filtered:
                    mae_value = calculate_mae(model_at_prem, prem_filtered)
        
        title = f'Station {station} - Model vs Observed'
        if mae_value is not None:
            title += f' (MAE: {mae_value:.3f} m)'
        
        ax.set_xlabel('Time (GMT)')
        ax.set_ylabel('Water Level (m)')
        ax.set_title(title)
        ax.legend()
        ax.grid(True, alpha=0.3)
        plt.xticks(rotation=45)
        plt.tight_layout()
        
        output_path = os.path.join(output_dir, f"station_{station}.jpg")
        plt.savefig(output_path, dpi=150)
        plt.close()
        print(f"Saved: {output_path}")
    
    print("All plots generated!")

if __name__ == "__main__":
    main()