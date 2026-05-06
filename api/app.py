import boto3
import logging
import sys
from datetime import datetime, timezone
from decimal import Decimal
from chalice import Chalice

#Logging Set Up Cause I forgot to do it the First Time
logging.basicConfig(
    filename='/tmp/pokemon-api.log',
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
logging.info("Pokemon API starting up")

app = Chalice(app_name='pokemon-api')



try:
    DYNAMODB = boto3.resource('dynamodb', region_name='us-east-1')
    TABLE = DYNAMODB.Table('pokemon-sightings')
    BUCKET = 'pokemon-tracker-plots-695210052602'
    logging.info("Initialized Successfully")
except Exception as e:
    logging.error("CRITICAL: Failed to Initialize")
    logging.error(e, exc_info=True)
    sys.exit(1)


def decimal_to_int(val):
    try:
        if isinstance(val, Decimal):
            return int(val) if val % 1 == 0 else float(val)
        return val
    except Exception as e:
        logging.error(f"Error Converting Decimals {val}")
        logging.error(e, exc_info=True)
        return 0



@app.route('/')
def index():
    logging.info("GET / called")
    try:
        result = {
            "about": "Tracks random Pokemon sightings every 10 minutes using PokeAPI. Collects HP, attack, defense, and speed stats over time to reveal trends across all 898 Pokemon.",
            "resources": ["current", "trend", "plot"]
        }
        logging.info("Successfully Returned Zone Apex")
        return result
    except Exception as e:
        logging.error("Error Making Zone Apex")
        logging.error(e, exc_info=True)
        return {
            "about": "Pokemon Tracker",
            "resources": ["current", "trend", "plot"]
        }



@app.route('/current')
def current():
    logging.info("GET /current called")

    try:
        logging.info("Scanning for Most Recent Sighting")
        result = TABLE.scan()
        items = result.get('Items', [])
        logging.info(f"Retrieved {len(items)} records from DynamoDB")
    except Exception as e:
        logging.error("Scan Failed in /current")
        logging.error(e, exc_info=True)
        return {"response": f"Error reading from database: {str(e)}"}

    if not items:
        logging.warning("No Pokemon Records Found it an Empty Table")
        return {"response": "We Spotted No Pokemon - Please check back soon!"}


    try:
        logging.info("Sorting Records by Time")
        for item in items:
            if 'timestamp' not in item:
                logging.warning(f"Record Missing Time: {item.get('id', 'no-id')}")
        items.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
        latest = items[0]
        logging.info(f"Most Recent Record: {latest.get('name', 'unknown')}")
    except Exception as e:
        logging.error("Error Sorting Records")
        logging.error(e, exc_info=True)
        return {"response": f"Error Sorting Records: {str(e)}"}

    try:
        name = latest.get('name', 'unknown')
        types = latest.get('types', [])
        hp = decimal_to_int(latest.get('hp', 0))
        attack = decimal_to_int(latest.get('attack', 0))
        defense = decimal_to_int(latest.get('defense', 0))
        speed = decimal_to_int(latest.get('speed', 0))
        ts = decimal_to_int(latest.get('timestamp', 0))
        logging.info(f"Extracted for {name} — HP:{hp} ATK:{attack} DEF:{defense} SPD:{speed}")
    except Exception as e:
        logging.error("Error Extracting from Record")
        logging.error(e, exc_info=True)
        return {"response": f"Error Extracting Record Data: {str(e)}"}

#Fix time code missing 
    try:
        if ts == 0:
            logging.warning("Time is 0 — Might be Bissing or Corrupted")
            dt = "unknown time"
        else:
            dt = datetime.fromtimestamp(ts, tz=timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        logging.info(f"Converted Time to: {dt}")
    except (OSError, OverflowError, ValueError) as e:
        logging.error(f"Invalid Time value {ts}")
        logging.error(e, exc_info=True)
        dt = "unknown time"
    except Exception as e:
        logging.error(f"Unexpected Rrror Converting Time {ts}")
        logging.error(e, exc_info=True)
        dt = "unknown time"


    try:
        response_str = (
            f"Most recent sighting: {name.capitalize()} "
            f"(Type: {'/'.join(types) if types else 'unknown'}) — "
            f"HP: {hp}, Attack: {attack}, Defense: {defense}, Speed: {speed} "
            f"— Sighted at {dt}"
        )
        logging.info(f"Returning /Current Response: {response_str}")
        return {"response": response_str}
    except Exception as e:
        logging.error("Error Making /Current Response String")
        logging.error(e, exc_info=True)
        return {"response": f"Error building response: {str(e)}"}



@app.route('/trend')
def trend():
    logging.info("GET /trend called")

    try:
        logging.info("Scanning for Trend Analysis")
        result = TABLE.scan()
        items = result.get('Items', [])
        logging.info(f"Retrieved {len(items)} Trend Analysis")
    except Exception as e:
        logging.error("DynamoDB Scan Failed in /trend")
        logging.error(e, exc_info=True)
        return {"response": f"Error Reading from Database: {str(e)}"}

    if not items:
        logging.warning("No Records for Trend Analysis")
        return {"response": "No Data Here — START EVERTHING OVER"}

    try:
        logging.info("Computing Frequency and Stat Averages")
        type_counts = {}
        total_attack = 0
        total_hp = 0

        for item in items:
            for ptype in item.get('types', []):
                type_counts[ptype] = type_counts.get(ptype, 0) + 1
            total_attack += decimal_to_int(item.get('attack', 0))
            total_hp += decimal_to_int(item.get('hp', 0))

        logging.info(f"Type Counts: {type_counts}")
        logging.info(f"Total Attack: {total_attack}, Total HP: {total_hp}")
    except Exception as e:
        logging.error("Error in Type Counts and Stat Sums")
        logging.error(e, exc_info=True)
        return {"response": f"Error in Trends: {str(e)}"}


    try:
        if not type_counts:
            logging.warning("No Types Found")
            most_common_type = "unknown"
            most_common_count = 0
        else:
            most_common_type = max(type_counts, key=type_counts.get)
            most_common_count = type_counts[most_common_type]
            logging.info(f"Most Common Cype: {most_common_type} ({most_common_count})")
    except ValueError as e:
        logging.error("ValueError calling max() on type_counts")
        logging.error(e, exc_info=True)
        most_common_type = "unknown"
        most_common_count = 0
    except Exception as e:
        logging.error("Unexpected Error in Finding Most Common Type")
        logging.error(e, exc_info=True)
        most_common_type = "unknown"
        most_common_count = 0

    try:
        avg_attack = round(total_attack / len(items), 1)
        avg_hp = round(total_hp / len(items), 1)
        logging.info(f"Avg Attack: {avg_attack}, Avg HP: {avg_hp}")
    except ZeroDivisionError:
        logging.error("ZeroDivisionError Computing Averages")
        avg_attack = 0
        avg_hp = 0
    except Exception as e:
        logging.error("Unexpected Error Computing Averages")
        logging.error(e, exc_info=True)
        avg_attack = 0
        avg_hp = 0

    try:
        response_str = (
            f"Total sightings: {len(items)} | "
            f"Most common type: {most_common_type} ({most_common_count} sightings) | "
            f"Avg HP: {avg_hp} | Avg Attack: {avg_attack}"
        )
        logging.info(f"Returning /Trend Response: {response_str}")
        return {"response": response_str}
    except Exception as e:
        logging.error("Error Making /Trend Response thing")
        logging.error(e, exc_info=True)
        return {"response": f"Error Making Trend Response: {str(e)}"}



@app.route('/plot')
def plot():
    logging.info("GET /plot called")
    try:
        plot_url = f'https://{BUCKET}.s3.amazonaws.com/plots/pokemon_latest.png'
        logging.info(f"Returning plot URL: {plot_url}")
        return {"response": plot_url}
    except Exception as e:
        logging.error("Error building plot URL")
        logging.error(e, exc_info=True)
        return {"response": f"Error building plot URL: {str(e)}"}

