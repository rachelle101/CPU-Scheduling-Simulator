"""
CPU Scheduling Simulator  (console core)
Algorithms: FCFS, SJF (non-preemptive), SRTF (preemptive SJF), Round Robin

Project files (keep them in the SAME folder):
    cpu_scheduling.py  -> the main core of the program (console + menu)
    index.html         -> the GUI / web version (opened by menu option 10)

How this file is organized:
    PART 1 - Console simulator   (menu options 1 to 9)
    PART 2 - Web version launcher (menu option 10, opens index.html in your browser)
    PART 3 - Main menu           (the program starts here)

Terms used:
    AT  = Arrival Time      BT  = Burst Time
    CT  = Completion Time   TAT = Turnaround Time (CT - AT)
    WT  = Waiting Time (TAT - BT)
    RT  = Response Time (first time on CPU - AT)
"""

import os
import webbrowser

# ===============================================================
# PART 1 - CONSOLE SIMULATOR
# ===============================================================

# ---------------------------------------------------------------
# GLOBAL DATA
# ---------------------------------------------------------------
processes = []          # each process is a dictionary: {"id": 0, "at": 0, "bt": 7}
algorithm = "FCFS"      # currently selected algorithm
quantum = 3             # time quantum for Round Robin

ALGORITHMS = ["FCFS", "SJF", "SRTF", "RR"]
ALGO_NAMES = {
    "FCFS": "First Come, First Served",
    "SJF": "Shortest Job First",
    "SRTF": "Shortest Remaining Time First",
    "RR": "Round Robin",
}


# ---------------------------------------------------------------
# SMALL HELPER FUNCTIONS
# ---------------------------------------------------------------
def name(pid):
    """Process names are P1, P2, P3... (id 0 is P1)."""
    return "P" + str(pid + 1)


def fmt(number):
    """Show whole numbers without decimals, otherwise 2 decimals."""
    if number == int(number):
        return str(int(number))
    return "{:.2f}".format(number)


def read_whole_number(message, minimum, default=None):
    """Keep asking until the user types a whole number >= minimum."""
    while True:
        text = input(message).strip()
        if text == "" and default is not None:
            return default
        if text.lstrip("-").isdigit() and int(text) >= minimum:
            return int(text)
        print("  Invalid! Please enter a whole number, " + str(minimum) + " or more.")


def add_segment(timeline, pid, start, end):
    """
    Add a block to the timeline (Gantt chart).
    pid = -1 means the CPU is idle.
    If the same process continues right after itself, we just extend the block.
    """
    if end <= start:
        return
    if len(timeline) > 0:
        last = timeline[-1]
        if last["id"] == pid and last["end"] == start:
            last["end"] = end
            return
    timeline.append({"id": pid, "start": start, "end": end})


# ---------------------------------------------------------------
# SCHEDULING ALGORITHMS
# Each one returns (timeline, log). Only Round Robin has a log.
# ---------------------------------------------------------------
def fcfs(procs):
    """First Come, First Served: run in order of arrival."""
    timeline = []
    time = 0

    ordered = sorted(procs, key=lambda p: (p["at"], p["id"]))
    for p in ordered:
        if time < p["at"]:                          # CPU waits for the process
            add_segment(timeline, -1, time, p["at"])
            time = p["at"]
        add_segment(timeline, p["id"], time, time + p["bt"])
        time = time + p["bt"]

    return timeline, []


def sjf(procs):
    """Shortest Job First (non-preemptive): pick the shortest burst among arrived processes."""
    timeline = []
    time = 0
    done = []                                       # ids of finished processes

    while len(done) < len(procs):
        # processes that already arrived and are not finished
        available = []
        for p in procs:
            if p["id"] not in done and p["at"] <= time:
                available.append(p)

        # nobody arrived yet -> CPU is idle until the next arrival
        if len(available) == 0:
            next_arrival = min(p["at"] for p in procs if p["id"] not in done)
            add_segment(timeline, -1, time, next_arrival)
            time = next_arrival
            continue

        # shortest burst wins (ties: earlier arrival, then smaller id)
        chosen = min(available, key=lambda p: (p["bt"], p["at"], p["id"]))
        add_segment(timeline, chosen["id"], time, time + chosen["bt"])
        time = time + chosen["bt"]
        done.append(chosen["id"])

    return timeline, []


def srtf(procs):
    """Shortest Remaining Time First (preemptive): re-decide every 1 time unit."""
    timeline = []
    time = 0
    remaining = {}
    for p in procs:
        remaining[p["id"]] = p["bt"]
    finished = 0
    current = -1                                    # process that ran in the last unit

    while finished < len(procs):
        available = []
        for p in procs:
            if remaining[p["id"]] > 0 and p["at"] <= time:
                available.append(p)

        # nobody to run -> idle for 1 unit
        if len(available) == 0:
            add_segment(timeline, -1, time, time + 1)
            time = time + 1
            current = -1
            continue

        # least remaining time wins
        # ties: keep the current process, then earlier arrival, then smaller id
        def priority(p):
            if p["id"] == current:
                stay = 0
            else:
                stay = 1
            return (remaining[p["id"]], stay, p["at"], p["id"])

        chosen = min(available, key=priority)
        current = chosen["id"]
        add_segment(timeline, current, time, time + 1)
        remaining[current] = remaining[current] - 1
        time = time + 1
        if remaining[current] == 0:
            finished = finished + 1

    return timeline, []


def admit_arrivals(by_arrival, time, remaining, queue, in_queue):
    """Put processes that have arrived (and are not queued yet) into the ready queue."""
    for p in by_arrival:
        if p["at"] <= time and p["id"] not in in_queue and remaining[p["id"]] > 0:
            queue.append(p["id"])
            in_queue.append(p["id"])


def round_robin(procs, q):
    """Round Robin: each process runs at most q time units, then goes to the back of the queue."""
    timeline = []
    log = []                                        # records every turn and the remaining burst
    time = 0
    remaining = {}
    for p in procs:
        remaining[p["id"]] = p["bt"]
    by_arrival = sorted(procs, key=lambda p: (p["at"], p["id"]))
    queue = []
    in_queue = []
    finished = 0

    admit_arrivals(by_arrival, time, remaining, queue, in_queue)

    while finished < len(procs):
        # queue empty -> CPU is idle until the next arrival
        if len(queue) == 0:
            waiting = [p["at"] for p in by_arrival
                       if remaining[p["id"]] > 0 and p["id"] not in in_queue]
            next_arrival = min(waiting)
            add_segment(timeline, -1, time, next_arrival)
            time = next_arrival
            admit_arrivals(by_arrival, time, remaining, queue, in_queue)
            continue

        pid = queue.pop(0)
        run_time = min(q, remaining[pid])
        start = time
        time = time + run_time
        remaining[pid] = remaining[pid] - run_time
        add_segment(timeline, pid, start, time)
        log.append({"id": pid, "start": start, "end": time, "rem": remaining[pid]})

        # new arrivals go into the queue BEFORE the process that was just running
        admit_arrivals(by_arrival, time, remaining, queue, in_queue)

        if remaining[pid] > 0:
            queue.append(pid)
        else:
            in_queue.remove(pid)
            finished = finished + 1

    return timeline, log


def run_algorithm(algo, procs, q):
    """Run the chosen algorithm by its short name."""
    if algo == "FCFS":
        return fcfs(procs)
    if algo == "SJF":
        return sjf(procs)
    if algo == "SRTF":
        return srtf(procs)
    return round_robin(procs, q)


# ---------------------------------------------------------------
# COMPUTING THE METRICS
# ---------------------------------------------------------------
def compute_metrics(procs, timeline):
    """
    Returns (rows, averages).
    rows     = one dictionary per process with ct, tat, wt, rt
    averages = dictionary with the average of each metric
    """
    rows = []
    for p in procs:
        # all blocks that belong to this process
        blocks = [s for s in timeline if s["id"] == p["id"]]
        completion = max(s["end"] for s in blocks)
        first_start = min(s["start"] for s in blocks)

        turnaround = completion - p["at"]
        waiting = turnaround - p["bt"]
        response = first_start - p["at"]

        rows.append({"id": p["id"], "at": p["at"], "bt": p["bt"],
                     "ct": completion, "tat": turnaround,
                     "wt": waiting, "rt": response})

    averages = {}
    for key in ["ct", "tat", "wt", "rt"]:
        total = sum(r[key] for r in rows)
        averages[key] = total / len(rows)

    return rows, averages


# ---------------------------------------------------------------
# DISPLAY FUNCTIONS
# ---------------------------------------------------------------
def line(char="=", length=60):
    print(char * length)


def show_processes():
    print()
    line()
    print("PROCESS LIST")
    line()
    if len(processes) == 0:
        print("No processes yet. Add one or load the sample.")
        return
    print("{:<10}{:<10}{:<10}".format("Process", "Arrival", "Burst"))
    line("-")
    for p in processes:
        print("{:<10}{:<10}{:<10}".format(name(p["id"]), p["at"], p["bt"]))


def show_gantt(timeline):
    """Draw the Gantt chart using text."""
    top = ""
    middle = ""
    times = ""

    for s in timeline:
        width = max(6, (s["end"] - s["start"]) * 2)     # longer run = wider block
        if s["id"] == -1:
            label = "idle"
        else:
            label = name(s["id"])
        top = top + "+" + "-" * width
        middle = middle + "|" + label.center(width)
        times = times + str(s["start"]).ljust(width + 1)

    top = top + "+"
    middle = middle + "|"
    times = times + str(timeline[-1]["end"])

    print(top)
    print(middle)
    print(top)
    print(times)


def show_metrics_table(rows, averages):
    print("{:<10}{:<6}{:<6}{:<8}{:<8}{:<8}{:<8}".format(
        "Process", "AT", "BT", "CT", "TAT", "WT", "RT"))
    line("-")
    for r in rows:
        print("{:<10}{:<6}{:<6}{:<8}{:<8}{:<8}{:<8}".format(
            name(r["id"]), r["at"], r["bt"], r["ct"], r["tat"], r["wt"], r["rt"]))
    line("-")
    print("{:<10}{:<6}{:<6}{:<8}{:<8}{:<8}{:<8}".format(
        "Average", "", "", fmt(averages["ct"]), fmt(averages["tat"]),
        fmt(averages["wt"]), fmt(averages["rt"])))


def show_rr_log(log):
    print("Each quantum and remaining burst time:")
    for l in log:
        print("  {} ran {}-{}   remaining = {}".format(
            name(l["id"]), l["start"], l["end"], l["rem"]))


# ---------------------------------------------------------------
# MENU ACTIONS
# ---------------------------------------------------------------
def add_process():
    print()
    at = read_whole_number("Arrival time (0 or more, Enter = 0): ", 0, default=0)
    bt = read_whole_number("Burst time (1 or more): ", 1)
    new_id = len(processes)
    processes.append({"id": new_id, "at": at, "bt": bt})
    print("Added " + name(new_id) + " (AT=" + str(at) + ", BT=" + str(bt) + ")")


def remove_process():
    if len(processes) == 0:
        print("\nNothing to remove.")
        return
    removed = processes.pop()
    print("\nRemoved " + name(removed["id"]) + ".")


def clear_processes():
    processes.clear()
    print("\nAll processes cleared.")


def load_sample():
    global quantum
    processes.clear()
    sample = [(0, 7), (1, 4), (2, 3), (3, 5)]
    for i in range(len(sample)):
        processes.append({"id": i, "at": sample[i][0], "bt": sample[i][1]})
    quantum = 3
    print("\nSample loaded (4 processes, time quantum = 3).")


def choose_algorithm():
    global algorithm
    print()
    for i in range(len(ALGORITHMS)):
        a = ALGORITHMS[i]
        print("  " + str(i + 1) + ". " + a + " - " + ALGO_NAMES[a])
    choice = read_whole_number("Choose (1-4): ", 1)
    if choice > 4:
        print("Invalid choice. Algorithm not changed.")
        return
    algorithm = ALGORITHMS[choice - 1]
    print("Algorithm set to " + algorithm + ".")


def set_quantum():
    global quantum
    quantum = read_whole_number("\nTime quantum (1 or more): ", 1)
    print("Time quantum set to " + str(quantum) + ".")


def run_simulation():
    if len(processes) == 0:
        print("\nAdd at least one process first.")
        return

    timeline, log = run_algorithm(algorithm, processes, quantum)
    rows, averages = compute_metrics(processes, timeline)

    print()
    line()
    title = "RESULTS: " + algorithm + " - " + ALGO_NAMES[algorithm]
    if algorithm == "RR":
        title = title + " (quantum = " + str(quantum) + ")"
    print(title)
    line()

    print("\nGantt chart:")
    show_gantt(timeline)

    print()
    show_metrics_table(rows, averages)

    if algorithm == "RR":
        print()
        show_rr_log(log)


def compare_all():
    if len(processes) == 0:
        print("\nAdd at least one process first.")
        return

    # run every algorithm and keep the averages
    results = {}
    for a in ALGORITHMS:
        timeline, log = run_algorithm(a, processes, quantum)
        rows, averages = compute_metrics(processes, timeline)
        results[a] = averages

    # lowest value of each metric (lower is better)
    best = {}
    for key in ["wt", "tat", "rt"]:
        best[key] = min(results[a][key] for a in ALGORITHMS)

    print()
    line()
    print("COMPARE ALL ALGORITHMS (RR quantum = " + str(quantum) + ")")
    line()
    print("{:<12}{:<14}{:<14}{:<14}".format("Algorithm", "Avg WT", "Avg TAT", "Avg RT"))
    line("-")
    for a in ALGORITHMS:
        cells = ""
        for key in ["wt", "tat", "rt"]:
            value = results[a][key]
            text = fmt(value)
            if value == best[key]:
                text = text + " *"
            cells = cells + text.ljust(14)
        print(a.ljust(12) + cells)
    print("\n* = best (lowest) value")

    # simple text bar charts
    chart_titles = {"wt": "Average waiting time",
                    "tat": "Average turnaround time",
                    "rt": "Average response time"}
    for key in ["wt", "tat", "rt"]:
        biggest = max(results[a][key] for a in ALGORITHMS)
        if biggest == 0:
            biggest = 1
        print("\n" + chart_titles[key])
        for a in ALGORITHMS:
            value = results[a][key]
            bar_length = max(1, round(value / biggest * 30))
            print("  {:<5}{} {}".format(a, "#" * bar_length, fmt(value)))

    # verdict
    print()
    for key in ["wt", "tat", "rt"]:
        winners = [a for a in ALGORITHMS if results[a][key] == best[key]]
        print("Lowest average " + key.upper() + ": " + ", ".join(winners))


# ===============================================================
# PART 2 - WEB VERSION LAUNCHER
# ===============================================================
def open_web_version():
    """Open index.html (the GUI file in the same folder) in the default browser."""
    folder = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(folder, "index.html")

    if not os.path.exists(path):
        print("\nCannot find index.html. Put it in the same folder as this program:")
        print("  " + folder)
        return

    print("\nWeb version: " + path)
    opened = webbrowser.open("file://" + path.replace("\\", "/"))
    if opened:
        print("Opening it in your browser...")
    else:
        print("Could not open the browser automatically. Open the file above yourself.")
    print("(The 3D view needs an internet connection.)")


# ===============================================================
# PART 3 - MAIN MENU
# ===============================================================
def show_menu():
    print()
    line()
    print("CPU SCHEDULING SIMULATOR")
    line()
    print("Algorithm: " + algorithm + "    Time quantum: " + str(quantum) +
          "    Processes: " + str(len(processes)))
    line("-")
    print(" 1. Add process")
    print(" 2. Remove last process")
    print(" 3. Clear all processes")
    print(" 4. Load sample")
    print(" 5. Show process list")
    print(" 6. Choose algorithm")
    print(" 7. Set time quantum (Round Robin)")
    print(" 8. Run simulation")
    print(" 9. Compare all algorithms")
    print("10. Open web version (browser)")
    print(" 0. Exit")
    line("-")


def main():
    load_sample()           # the web version also starts with the sample processes

    while True:
        show_menu()
        choice = input("Enter choice: ").strip()

        if choice == "1":
            add_process()
        elif choice == "2":
            remove_process()
        elif choice == "3":
            clear_processes()
        elif choice == "4":
            load_sample()
        elif choice == "5":
            show_processes()
        elif choice == "6":
            choose_algorithm()
        elif choice == "7":
            set_quantum()
        elif choice == "8":
            run_simulation()
        elif choice == "9":
            compare_all()
        elif choice == "10":
            open_web_version()
        elif choice == "0":
            print("\nGoodbye!")
            break
        else:
            print("\nInvalid choice. Please enter a number from 0 to 10.")


# ---------------------------------------------------------------
# START THE PROGRAM (must stay at the very bottom of the file)
# ---------------------------------------------------------------
if __name__ == "__main__":
    main()
