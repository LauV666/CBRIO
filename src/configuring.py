import subprocess
import os
import time
import random
import glob
from datetime import datetime

file_path = os.path.abspath(__file__ + '/../..')


def scenario_file(cutoffTime, instanceIndexFile, featureFile, paramFile, output):
    training = instanceIndexFile
    testing = training
    scenarioFile = (f'{output}/scenario.txt')
    FILE = open(scenarioFile, "w+")
    lines = []
    lines.append(f"algo = {file_path}/src/cluster_solver.py\n")
    lines.append("execdir = ./\n")
    lines.append("deterministic = 0\n")
    lines.append("run_obj = RUNTIME\n")
    lines.append("overall_obj = MEAN10\n")
    lines.append(f"target_run_cputime_limit = {str(cutoffTime)}\n")
    lines.append(f"paramfile = {paramFile}\n")
    lines.append(f"instance_file = {training}\n")
    if featureFile is not None:
        lines.append(f"feature_file = {featureFile}\n")
    lines.append(f"test_instance_file = {testing}\n")
    lines.append(f"outdir = {output}/output")
    FILE.writelines(lines)
    FILE.close()


def run(runs, Timeout, initialInc, outputPath, logFile):
    os.chdir(f"{file_path}/AC")
    pool = set()
    seedList = []
    while len(seedList) <= len(runs):
        seed = random.randint(1, 10000000)
        if seed not in seedList:
            seedList.append(seed)
    for i, run_number in enumerate(runs):
        scenario_file = f"{outputPath}/run{run_number}/scenario.txt"
        base_cmd = (
            f"./smac --scenario-file {scenario_file} "
            f"--wallclock-limit {Timeout} "
            f"--seed {seedList[i]} --validation false "
            "--console-log-level OFF --log-level TRACE"
        )

        # Add initial incumbent if provided
        if initialInc:
            cmd = base_cmd + f' --initial-incumbent "{initialInc}"'
        else:
            cmd = base_cmd

        pool.add(subprocess.Popen(cmd, shell=True))

    finished = False
    estimated_time = 0

    while not finished:
        time.sleep(20)
        estimated_time += 20

        # Check completed processes
        finished_pid = [pid for pid in pool if pid.poll() is not None]
        pool -= set(finished_pid)

        # Exit loop if all processes are finished
        if not pool:
            finished = True

        # Log every 10 minutes
        if estimated_time % 600 == 0:
            logFile.write(f"{datetime.now()}\n")
            logFile.write(f"Now {len(pool)} AC tasks are running\n")
            logFile.flush()

            # Log memory usage
            cmd = "free -m"
            logFile.write(subprocess.check_output(cmd, shell=True).decode())
            logFile.flush()

            # Log running tasks
            cmd = "ps r | wc -l"
            logFile.write(f"Now running tasks: {subprocess.check_output(cmd, shell=True).decode()}")
            logFile.flush()

    # Change back to the original directory
    os.chdir(os.path.dirname(__file__))


def gathering(ac_runs, outpath):
    configs = {}
    # full_configs = {}
    for run in range(1, ac_runs + 1):
        output_dir = glob.glob(f"{outpath}/run{run}/output/run{run}/log-run*.txt")[0]
        with open(output_dir, "r") as file:
            lines = file.read().strip()
            lines = lines[lines.find('has finished'):]
            lines = lines[lines.find('-@1'):]
            configs[run] = lines.split('\n')[0]

        # output_dir = glob.glob(f"{outpath}/run{run}/output/run{run}/detailed-traj-run-*.csv")[0]
        # with open(output_dir, 'r') as file:
        #     line = file.read().strip().split('\n')[-1]
        #     line = line.replace(' ', '').replace('"', '')
        #     full_config = line.split(',')[5:-1]
        #     for j, value in enumerate(full_config):
        #         full_config[j] = f"-{value.replace('=', ' ')}"
        #     full_configs[run] = ' '.join(full_config)

    return configs


def configuring(initialInc, featureFile, trainIns, paramFile, outputPath, configTime, cutoffTime, AC_time,
                logFile):
    logFile.write('--------------Configuration Phase: Training--------------------\n')
    runs = range(1, AC_time + 1)
    for runNum in runs:
        output = f'{outputPath}/run{runNum}'
        cmd = f'mkdir {output}'
        p = subprocess.Popen(cmd, shell=True)
        p.communicate()
        ins_file = f'{output}/train'
        with open(ins_file, 'w+') as f:
            ins = '\n'.join(trainIns)
            f.write(ins)
        scenario_file(cutoffTime, ins_file, featureFile, paramFile, output)

    logFile.write(f'Executing {AC_time} runs\n')
    run(runs, configTime, initialInc, outputPath, logFile)
    configs = gathering(AC_time, outputPath)

    return configs


