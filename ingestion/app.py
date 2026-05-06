import random
import boto3
import requests
import logging
import sys
from io import BytesIO
from datetime import datetime, timezone
from chalice import Chalice, Rate

### Setting up Logging FOR REAL This Time
logging.basicConfig(
    filename='/tmp/pokemon-ingestion.log',
    filemode='a',
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(
    logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
)
logging.getLogger().addHandler(console_handler)
logging.info("Pokemon Ingestion Lambda Beginning")

app = Chalice(app_name='pokemon-ingestion')


try:
    DYNAMODB = boto3.resource('dynamodb', region_name='us-east-1')
    TABLE = DYNAMODB.Table('pokemon-sightings')
    S3 = boto3.client('s3', region_name='us-east-1')
    BUCKET = 'pokemon-tracker-plots-695210052602'
    TOTAL_POKEMON = 898
    logging.info("AWS Initialized Successfully")
except Exception as e:
    logging.error("CRITICAL: Failed to Initialize")
    logging.error(e, exc_info=True)
    sys.exit(1)
###EVIL CODE BELOW 


##INFECTED ABOBE HERE

@app.schedule(Rate(10, unit=Rate.MINUTES))
def ingest_pokemon(event):
    logging.info("=== Ingestion is Triggered ===")

    try:
        pokemon_id = random.randint(1, TOTAL_POKEMON)
        logging.info(f"Selected Pokemon ID: {pokemon_id}")
    except Exception as e:
        logging.error("Failed to Generate Rando")
        logging.error(e, exc_info=True)
        return {'status': 'error', 'message': str(e)}

    try:
        url = f'https://pokeapi.co/api/v2/pokemon/{pokemon_id}'
        logging.info(f"Fetching from PokeAPI: {url}")
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        logging.info(f"Successfully got Pokemon ID {pokemon_id}")
    except requests.exceptions.Timeout:
        logging.error(f"Timeout Pokemon ID {pokemon_id}")
        return {'status': 'error', 'message': 'PokeAPI timed out'}
    except requests.exceptions.HTTPError as e:
        logging.error(f"HTTP error Pokemon ID {pokemon_id}")
        logging.error(e, exc_info=True)
        return {'status': 'error', 'message': str(e)}
    except requests.exceptions.ConnectionError as e:
        logging.error(f"Connection Error Pokemon ID {pokemon_id}")
        logging.error(e, exc_info=True)
        return {'status': 'error', 'message': str(e)}
    except ValueError as e:
        logging.error(f"Invalid JSON for ID {pokemon_id}")
        logging.error(e, exc_info=True)
        return {'status': 'error', 'message': 'Invalid JSON from PokeAPI'}
    except Exception as e:
        logging.error(f"Unexpected Error {pokemon_id}")
        logging.error(e, exc_info=True)
        return {'status': 'error', 'message': str(e)}

    try:
        name = data['name']
        logging.info(f"Parsing for: {name}")
    except KeyError as e:
        logging.error("'name' Missing")
        logging.error(e, exc_info=True)
        return {'status': 'error', 'message': 'Missing name in API response'}

    try:
        types = []
        for t in data.get('types', []):
            try:
                types.append(t['type']['name'])
            except KeyError as e:
                logging.warning(f"Skipping Malformed Entry: {e}")
        logging.info(f"Parsed types {name}: {types}")
    except Exception as e:
        logging.error(f"Error Parsing Type {name}")
        logging.error(e, exc_info=True)
        types = []

    try:
        stats = {}
        for s in data.get('stats', []):
            try:
                stats[s['stat']['name']] = s['base_stat']
            except KeyError as e:
                logging.warning(f"Skipping Malformed Entry: {e}")
        logging.info(f"Parsed Stats {name}: {stats}")
    except Exception as e:
        logging.error(f"Error Parsing {name}")
        logging.error(e, exc_info=True)
        stats = {}

    try:
        timestamp = int(datetime.now(timezone.utc).timestamp())
        item = {
            'id': f'{name}-{timestamp}',
            'timestamp': timestamp,
            'name': name,
            'types': types,
            'hp': stats.get('hp', 0),
            'attack': stats.get('attack', 0),
            'defense': stats.get('defense', 0),
            'speed': stats.get('speed', 0),
            'special_attack': stats.get('special-attack', 0),
            'special_defense': stats.get('special-defense', 0),
            'pokemon_id': pokemon_id
        }
        logging.info(f"Saving to DynamoDB: {item}")
        TABLE.put_item(Item=item)
        logging.info(f"Successfully Saved {name} to DynamoDB")
    except Exception as e:
        logging.error(f"Failed to Save {name} to DynamoDB")
        logging.error(e, exc_info=True)
        return {'status': 'error', 'message': str(e)}

    logging.info(f"=== Done: caught {name} (ID: {pokemon_id}) ===")
    return {'status': 'ok', 'pokemon': name, 'types': types}
