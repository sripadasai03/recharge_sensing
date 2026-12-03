"""Prepare the Hyderabad maps and refresh groundwater screening scores.

Run this through data.bat. Existing downloaded GeoTIFFs are reused.
Unavailable services are reported; no missing measurements are invented.
"""
from __future__ import annotations
from pathlib import Path
import sys
from . import maps, rain, sources, scores, places, rock

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'data'/'raw'

def main():
    RAW.mkdir(parents=True,exist_ok=True)
    print('\nSTEP 1 / 5 - Land-cover and elevation maps',flush=True)
    ready=maps.main()==0
    if not ready:
        print('Land-cover and elevation are required. Check data/raw/download_manifest.json',flush=True)
        return 1

    print('\nSTEP 2 / 5 - Rainfall (reuse local files when available)',flush=True)
    has_rain=any(RAW.glob('rainfall_era5_*.tif')) or any(RAW.glob('rainfall_chirps_*.tif'))
    if has_rain:
        print('Rainfall files already exist. Skipping download.',flush=True)
    else:
        try: rain.build()
        except Exception as ex: print('Rainfall not available:',str(ex)[:220],flush=True)

    print('\nSTEP 3 / 5 - Soil sand and clay',flush=True)
    soil_files=[RAW/'soilgrids_sand_0-5cm.tif',RAW/'soilgrids_clay_0-5cm.tif']
    if all(f.exists() for f in soil_files):
        print('Soil files already exist. Skipping download.',flush=True)
    else:
        # Preserve the sources downloader, but invoke only the soil subset.
        args=sys.argv
        try:
            sys.argv=['sources','--sources','soil']
            sources.main()
        except Exception as ex: print('Soil not available:',str(ex)[:220],flush=True)
        finally: sys.argv=args

    print('\nSTEP 4 / 5 - Rock and recharge information',flush=True)
    try: rock.fetch()
    except Exception as ex: print('Rock information not available:',str(ex)[:200],flush=True)

    print('\nSTEP 5 / 5 - Calculate scores and place names',flush=True)
    try:
        result=scores.build()
        print('Available factors:',', '.join(result['metadata']['sources_used']),flush=True)
        print('Missing factors:',', '.join(result['metadata']['sources_missing']),flush=True)
        try: places.enrich(max_online=8)
        except Exception as ex: print('Place names unavailable:',str(ex)[:150],flush=True)
    except Exception as ex:
        print('Could not update scores:',ex,flush=True)
        return 1
    print('\nFinished. Restart the website to see the updated values.',flush=True)
    return 0

if __name__=='__main__': raise SystemExit(main())
