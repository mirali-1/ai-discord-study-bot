# stats.py

import time
import json
import os

DATA_FILE = "stats_data.json"

# 🔹 USER STATS STORAGE
user_stats = {}


# 🔹 LOAD DATA FROM FILE
def load_stats():
    global user_stats

    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            try:
                user_stats = json.load(f)
            except json.JSONDecodeError:
                user_stats = {}
    else:
        user_stats = {}


# 🔹 SAVE DATA TO FILE
def save_stats():
    with open(DATA_FILE, "w") as f:
        json.dump(user_stats, f, indent=4)


def update_general_stats(user_id):
    current_time = time.time()
    user_id = str(user_id)

    if user_id not in user_stats:
        user_stats[user_id] = {
            "questions": 0,
            "last_active": current_time,
            "subjects": {}
        }

    user_stats[user_id]["questions"] += 1
    user_stats[user_id]["last_active"] = current_time

    save_stats()


def update_subject_stats(user_id, subject):
    user_id = str(user_id)

    if user_id not in user_stats:
        user_stats[user_id] = {
            "questions": 0,
            "last_active": time.time(),
            "subjects": {}
        }

    if subject not in user_stats[user_id]["subjects"]:
        user_stats[user_id]["subjects"][subject] = 0

    user_stats[user_id]["subjects"][subject] += 1

    save_stats()


def get_user_stats(user_id):
    return user_stats.get(str(user_id), None)


def reset_user_stats(user_id):
    user_id = str(user_id)

    if user_id in user_stats:
        del user_stats[user_id]
        save_stats()