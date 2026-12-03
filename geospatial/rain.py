"""Download Hyderabad historical precipitation from the Open-Meteo ERA5 archive.

No invented weather values. Each returned daily precipitation time series is checked,
aggregated to actual calendar-year totals and saved at approximately native
ERA5 resolution. This is gridded reanalysis, not neighborhood rain gauges.

Run: python geospatial/rain.py
"""
from __future__ import annotations
import json, time
from pathlib import Path
from collections import defaultdict
import numpy as np
import requests
import rasterio
from rasterio.transform import from_origin
from .sources import AOI, RAW

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = 'https://archive-api.open-meteo.com/v1/archive'
YEARS = (2023, 2024, 2025)
GRID = 2  # Regional ~25 km ERA5; cells are display bins, not finer measured resolution

def validate_series(payload):
    daily=payload.get('daily') or {}
    dates=daily.get('time') or []
    readings=daily.get('precipitation_sum') or []
    if len(dates)<1090 or len(dates)!=len(readings):
        raise ValueError('Archive returned an incomplete rainfall series')
    totals=defaultdict(float); counts=defaultdict(int)
    for date, value in zip(dates, readings):
        y=int(date[:4])
        if y not in YEARS: continue
        if value is None or not np.isfinite(float(value)) or float(value)<0:
            raise ValueError(f'Missing or invalid rain value at {date}')
        totals[y]+=float(value)
        counts[y]+=1
    for y in YEARS:
        expected=366 if y%4==0 else 365
        if counts[y]!=expected:
            raise ValueError(f'Year {y} has only {counts[y]} of {expected} daily values')
    return {y:round(totals[y],3) for y in YEARS}

def fetch_point(i, j, lat, lon, session):
    cache=RAW/f'era5_point_{i}_{j}.json'
    if cache.exists():
        saved=json.loads(cache.read_text('utf-8'))
        if saved.get('latitude_requested')==lat and saved.get('longitude_requested')==lon:
            return {int(k):float(v) for k,v in saved['annual_mm'].items()}
    params={'latitude':lat,'longitude':lon,'start_date':'2023-01-01',
            'end_date':'2025-12-31','daily':'precipitation_sum',
            'timezone':'UTC','models':'era5'}
    last=None
    for attempt in range(3):
        try:
            r=session.get(ARCHIVE,params=params,timeout=95)
            r.raise_for_status()
            data=r.json()
            if data.get('error'):
                raise ValueError(data.get('reason') or 'Open-Meteo API error')
            annual=validate_series(data)
            cache.write_text(json.dumps({'latitude_requested':lat,'longitude_requested':lon,
                'latitude_returned':data.get('latitude'),'longitude_returned':data.get('longitude'),
                'annual_mm':annual,'source':'Open-Meteo ERA5 daily precipitation_sum',
                'api_url':r.url},indent=2),encoding='utf-8')
            return annual
        except (requests.RequestException, ValueError, KeyError) as exc:
            last=exc
            if attempt<2:time.sleep(3*(attempt+1))
    raise RuntimeError(f'Rainfall point {i},{j} could not be downloaded: {last}')

def build():
    RAW.mkdir(parents=True,exist_ok=True)
    xmin,ymin,xmax,ymax=AOI
    dx=(xmax-xmin)/GRID;dy=(ymax-ymin)/GRID
    arrays={y:np.full((GRID,GRID),np.nan,dtype='float32') for y in YEARS}
    with requests.Session() as session:
        for row in range(GRID):
            lat=round(ymax-(row+.5)*dy,6)
            for col in range(GRID):
                lon=round(xmin+(col+.5)*dx,6)
                print(f'Fetching ERA5-Land rainfall: {row*GRID+col+1}/{GRID*GRID} ({lat}, {lon})',flush=True)
                years=fetch_point(row,col,lat,lon,session)
                for y in YEARS:arrays[y][row,col]=years[y]
    tr=from_origin(xmin,ymax,dx,dy)
    for y,arr in arrays.items():
        if not np.isfinite(arr).all():raise RuntimeError(f'Missing rainfall values for {y}')
        path=RAW/f'rainfall_era5_{y}.tif'
        with rasterio.open(path,'w',driver='GTiff',width=GRID,height=GRID,count=1,
                dtype='float32',crs='EPSG:4326',transform=tr,nodata=-9999,compress='deflate') as ds:
            ds.write(arr,1)
        print('Saved',path,flush=True)
    manifest_path=RAW/'download_manifest.json'
    manifest=json.loads(manifest_path.read_text('utf-8')) if manifest_path.exists() else {}
    manifest.setdefault('downloaded_files',{})['rainfall_era5']={
        'source':'Open-Meteo Historical Weather API / ECMWF ERA5',
        'temporal_coverage':'2023–2025 complete calendar years',
        'original_resolution':'~0.25° / 25 km; this 2x2 display map does not provide street-level detail',
        'method':'annual sums of daily precipitation_sum (mm); regional model reanalysis',
        'files':[f'data/raw/rainfall_era5_{y}.tif' for y in YEARS],
        'reference':'https://open-meteo.com/en/docs/historical-weather-api'}
    manifest.setdefault('errors',{}).pop('rainfall_era5_land',None)
    manifest_path.write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    return True

if __name__=='__main__':
    build()
