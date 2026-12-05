import argparse
import os

from .core import DEMO_URL, load, profile
from .metrics import install_views

parser = argparse.ArgumentParser(description='SupplyIQ database administration')
action = parser.add_mutually_exclusive_group(required=True)
action.add_argument('--warehouse', help='Build the PostgreSQL warehouse from all nine Olist CSVs')
action.add_argument('--olist', help='Load extracted historical Olist CSV files')
action.add_argument('--init-demo', action='store_true', help='Initialize a separate synthetic database')
action.add_argument('--install-analytics', action='store_true', help='Install views for interactive SQL clients')
args = parser.parse_args()

if args.init_demo:
    print(load(demo=True, target=os.getenv('SUPPLYIQ_DEMO_DATABASE_URL', DEMO_URL)))
elif args.warehouse:
    from .warehouse import WarehouseValidationError, load_warehouse
    try:
        print(load_warehouse(args.warehouse))
    except WarehouseValidationError as error:
        parser.exit(1, f'Warehouse validation failed: {error}\n')
    except Exception as error:
        parser.exit(1, f'Warehouse refresh failed ({type(error).__name__}). Check the warehouse audit.\n')
elif args.olist:
    print(load(args.olist))
else:
    if profile() == 'public':
        parser.error('The public profile is read-only')
    install_views()
    print('Installed analytics views')
