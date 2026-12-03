"""Download the two essential REAL Hyderabad map layers without Google Earth Engine.

WorldCover: directly read the cropped window from ESA public AWS Cloud-Optimized GeoTIFF.
Terrain: public Mapzen/AWS SRTM HGT.gz tile (only one tile for the pilot AOI).
This script does not fabricate measurements; it leaves missing downloads missing.
"""
from __future__ import annotations
import gzip, json, math, tempfile, time
from pathlib import Path
import requests
import numpy as np
import rasterio
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from .sources import AOI, RAW, ROOT, crop_to_file, pc_collection

WORLD_COVER='https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N15E078_Map.tif'
SRTM_URL='https://s3.amazonaws.com/elevation-tiles-prod/skadi/N17/N17E078.hgt.gz'
LAND=RAW/'landcover_esa_worldcover_2021.tif'
DEM=RAW/'elevation_srtm.tif'


def valid(path):
    try:
        with rasterio.open(path) as ds:
            return ds.width>10 and ds.height>10 and ds.crs is not None and ds.count>=1
    except (OSError, rasterio.errors.RasterioIOError):return False


def save_manifest(name,info,error=None):
    manifestfile=RAW/'download_manifest.json'
    try:manifest=json.loads(manifestfile.read_text('utf-8'))
    except (OSError,ValueError):manifest={}
    manifest['study_area_bbox_wgs84']=list(AOI)
    manifest.setdefault('downloaded_files',{})
    manifest.setdefault('errors',{})
    if error:
        manifest['errors'][name]=str(error)
    else:
        manifest['errors'].pop(name,None)
        manifest['downloaded_files'][name]=info
    manifestfile.write_text(json.dumps(manifest,indent=2),encoding='utf-8')


def fetch_landcover():
    if valid(LAND):
        print('Land cover already available: no need to download again', flush=True)
        return True
    last=None
    for i,source in enumerate(('ESA public COG','Planetary Computer signed COG')):
        try:
            print(f'WorldCover attempt {i+1}/2 via {source}',flush=True)
            if i==0:
                # GDAL HTTP range read: fetch ONLY Hyderabad window rather than a whole 3x3 degree tile.
                with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',
                        GDAL_HTTP_MAX_RETRY='4', GDAL_HTTP_RETRY_DELAY='2',
                        GDAL_HTTP_TIMEOUT='40', GDAL_HTTP_CONNECTTIMEOUT='15',
                        VSI_CACHE='TRUE',VSI_CACHE_SIZE='33554432'):
                    crop_to_file(WORLD_COVER,LAND)
                ref={'source':'ESA WorldCover 2021 v200 (public ESA AWS COG)', 'url':WORLD_COVER}
            else:
                ref=pc_collection('esa-worldcover','map',LAND,year=2021)
            if not valid(LAND):raise ValueError('Downloaded land-cover raster invalid')
            save_manifest('landcover',dict(ref,path='data/raw/'+LAND.name, resolution='10m'))
            return True
        except Exception as e:
            last=e
            print('  Attempt unsuccessful:',str(e)[:220],flush=True)
            if LAND.exists():LAND.unlink()
    save_manifest('landcover',{},error=str(last))
    return False


def fetch_elevation():
    if valid(DEM):
        print('Terrain elevation already available: no need to download again',flush=True)
        return True
    print('Downloading Hyderabad SRTM elevation tile (one small gz file)',flush=True)
    try:
        local_gzip=RAW/'N17E078.hgt.gz'
        if local_gzip.exists():
            print('  Using user-downloaded SRTM archive',local_gzip.name,flush=True)
            compressed=local_gzip.read_bytes()
        else:
            r=requests.get(SRTM_URL,timeout=(15,120))
            r.raise_for_status()
            compressed=r.content
            local_gzip.write_bytes(compressed)
        payload=gzip.decompress(compressed) if compressed[:2]==b"\x1f\x8b" else compressed
        if len(payload)%2:raise ValueError('Incorrect compressed HGT byte count')
        n=math.isqrt(len(payload)//2)
        if n*n*2!=len(payload) or n not in (1201,3601):
            raise ValueError('Expected a standard 1201 or 3601 square HGT tile; received size '+str(len(payload)))
        data=np.frombuffer(payload,dtype='>i2').reshape((n,n)).copy()
        # Upper-left pixel center is on tile northern boundary, hence half-pixel origin offset.
        delta=1/(n-1)
        transform=from_origin(78-delta/2,18+delta/2,delta,delta)
        with MemoryFile() as mem:
            with mem.open(driver='GTiff',width=n,height=n,count=1,dtype='int16',
                          crs='EPSG:4326',transform=transform,nodata=-32768) as ds:ds.write(data,1)
            crop_to_file(mem.name,DEM)
        if not valid(DEM):raise ValueError('Exported elevation TIFF invalid')
        save_manifest('elevation',{'source':'SRTM 1 arc-second terrain via Mapzen AWS Terrain Tiles',
            'url':SRTM_URL,'path':'data/raw/'+DEM.name,'resolution':'~30 m'})
        print('  Elevation ready',flush=True)
        return True
    except Exception as e:
        print('  SRTM download unsuccessful:',str(e)[:230],flush=True)
        save_manifest('elevation',{},error=str(e))
        return False


def main():
    RAW.mkdir(parents=True,exist_ok=True)
    a=fetch_landcover()
    b=fetch_elevation()
    print('Land cover:','READY' if a else 'MISSING')
    print('Terrain:','READY' if b else 'MISSING')
    if not (a and b):
        print('Unable to create new recharge score from incomplete remote data.')
        print('Check data/raw/download_manifest.json for the exact download issue.')
        return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
