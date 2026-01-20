import json

import requests
import time
import os
from datetime import datetime

# ================= CONFIGURATION =================
with open("config.json", "r") as f:
    conf = json.load(f)

TOMTOM_KEY = conf["TOMTOM_KEY"]

SOURCE_COORDS = conf["SOURCE_COORDS"]
DEST_COORDS = conf["DEST_COORDS"]

START_TIME_STR = conf["START_TIME_STR"]
END_TIME_STR = conf["END_TIME_STR"]

GOOD_TIME_CAR = conf["GOOD_TIME_CAR"]
GOOD_TIME_BIKE = conf["GOOD_TIME_BIKE"]

# # 5. EMAIL SETTINGS
# EMAIL_SENDER = "jigyansoo@gmail.com"
# EMAIL_PASSWORD = "your_app_password"  # 16-char App Password
# EMAIL_RECEIVER = "destination_email@gmail.com"

LOG_FILE = conf["LOG_FILE"]

# =================================================

last_alert_time = None

def get_tomtom_duration(start_geo, end_geo, vehicle_mode):
    """
    Fetches real-time travel duration from TomTom API.
    vehicle_mode: 'car' or 'motorcycle'
    """
    try:
        # TomTom API Endpoint
        base_url = "https://api.tomtom.com/routing/1/calculateRoute"
        
        # specific string format required by TomTom: start_lat,start_lon:end_lat,end_lon
        route_str = f"{start_geo}:{end_geo}"
        
        # Build URL
        url = (
            f"{base_url}/{route_str}/json"
            f"?key={TOMTOM_KEY}"
            f"&travelMode={vehicle_mode}"
            f"&traffic=true"  # IMPORTANT: Considering Real-time Traffic
        )

        response = requests.get(url)
        data = response.json()

        if response.status_code == 200:
            # Duration is in seconds
            seconds = data['routes'][0]['summary']['travelTimeInSeconds']
            return round(seconds / 60)
        else:
            print(f"API Error ({vehicle_mode}): {data}")
            return None

    except Exception as e:
        print(f"Connection Error: {e}")
        return None


def parse_time_str(t_str):
    now = datetime.now()
    t = datetime.strptime(t_str, "%H:%M").time()
    return now.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)

def analyze_log():
    """Reads the log file at the end of the day and finds the best time."""
    if not os.path.exists(LOG_FILE): return

    best_car = (None, float('inf'))
    best_bike = (None, float('inf'))

    with open(LOG_FILE, 'r') as f:
        lines = f.readlines()
        
    for line in lines:
        if "|" not in line or "Time" not in line: continue
        # Parse line: Time: 09:10 | Car: 50 mins | Bike: 35 mins
        parts = line.strip().split(" | ")
        t_stamp = parts[0].split(": ")[1]
        
        try:
            dur_car = int(parts[1].split(": ")[1].replace(" mins", ""))
            dur_bike = int(parts[2].split(": ")[1].replace(" mins", ""))
            
            if dur_car < best_car[1]: best_car = (t_stamp, dur_car)
            if dur_bike < best_bike[1]: best_bike = (t_stamp, dur_bike)
        except:
            continue

    summary = (
        f"\n=== FINAL REPORT {datetime.now().date()} ===\n"
        f"Best Car Time: {best_car[0]} ({best_car[1]} mins)\n"
        f"Best Bike Time: {best_bike[0]} ({best_bike[1]} mins)\n"
        f"==========================================\n"
    )
    with open(LOG_FILE, "a") as f: f.write(summary)
    print(summary)

def main():
    global last_alert_time
    
    start_dt = parse_time_str(START_TIME_STR)
    end_dt = parse_time_str(END_TIME_STR)
    
    # Initialize File
    if not os.path.exists(LOG_FILE):
        with open(LOG_FILE, "w") as f:
            f.write("Time: HH:MM | Car: Duration | Bike: Duration\n")

    print(f"Traffic Monitor Started: {START_TIME_STR} to {END_TIME_STR}")

    while True:
        now = datetime.now()

        if now < start_dt:
            print(f"Waiting for start ({START_TIME_STR})...")
            time.sleep(60)
            continue
            
        if now > end_dt:
            print("End time reached. Generating Report...")
            analyze_log()
            break

        # FETCH DATA
        print(f"Checking traffic at {now.strftime('%H:%M')}...")
        t_car = get_tomtom_duration(SOURCE_COORDS, DEST_COORDS, 'car')
        t_bike = get_tomtom_duration(SOURCE_COORDS, DEST_COORDS, 'motorcycle')

        if t_car and t_bike:
            # Log it
            entry = f"Time: {now.strftime('%H:%M')} | Car: {t_car} mins | Bike: {t_bike} mins\n"
            with open(LOG_FILE, "a") as f: f.write(entry)
            print(f"Logged: {entry.strip()}")

            # Alert Logic
            trigger = False
            alert_mode = ""
            alert_val = 0

            if t_car <= GOOD_TIME_CAR:
                trigger = True; alert_mode = "Car"; alert_val = t_car
            elif t_bike <= GOOD_TIME_BIKE:
                trigger = True; alert_mode = "Bike"; alert_val = t_bike
            
            # Cooldown check (30 mins)
            if trigger:
                entry = f"This is a good time to leave -- Time: {now.strftime('%H:%M')} | Car: {t_car} mins | Bike: {t_bike} mins\n"
                with open(LOG_FILE, "a") as f: f.write(entry)

        time.sleep(600) # Sleep 10 mins

if __name__ == "__main__":
    main()