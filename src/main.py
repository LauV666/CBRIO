import copy
import os
import subprocess
import sys
import time
import numpy as np
from clustering import get_ins_set
from configuring import configuring
from utils import *
from initialization import *

file_path = os.path.abspath(__file__ + '/../..')
file_path1 = '/home/liuwei/ACPP'

# parameter file and algorithm number
scenario = 'SAT'
domain = 'nqueen'  # unif-k5 or K3
# scenario = 'TSP'
# domain = 'TSP1'  # TSP 1-3
mode = 'few'

algNum = 8
AC_time = 5
testNum = 1
maxGenerationIte = 4
mu = 0.2
cityLowerB, cityUpperB = [900, 1100]
changeP = [0.1, 0.3]
Tabu = []
fail_to_improved = [False for i in range(algNum)]

instanceIndexFile = None
paramFile = None
solutionFile = None
featureFile = None

totalTime = 3600 * 24 * 2
if scenario == 'SAT':
    paramFile = f'{file_path}/Solver/paramfile/Single_lingeling_ala_pcs.txt'
    instanceIndexFile = f'{file_path1}/{scenario}/{domain}/indices/SAT_{mode}_index'
    featureFile = f'{file_path1}/{scenario}/{domain}/indices/whole_instance_feature'
    configurationTime = int(3600 * 2)
    cutoffTime = 100
elif scenario == 'TSP':
    paramFile = f'{file_path}/Solver/paramfile/Single_lkh_pcs.txt'
    if cityLowerB == cityUpperB:
        instanceIndexFile = f'{file_path1}/{scenario}/city{cityLowerB}-{cityUpperB}/indices/tsp_{mode}_index'
        solutionFile = f'{file_path1}/{scenario}/city{cityLowerB}-{cityUpperB}/indices/TSP_optimum.json'
    else:
        instanceIndexFile = f'{file_path1}/{scenario}/city{cityLowerB}-{cityUpperB}/{domain}/indices/tsp_{mode}_index'
        solutionFile = f'{file_path1}/{scenario}/city{cityLowerB}-{cityUpperB}/{domain}/indices/TSP_optimum.json'
    configurationTime = int(3600 * 1.5)
    cutoffTime = 1

logFile = open('log.txt', 'w+', buffering=1)

cmd = f'rm -r {file_path}/output'
p = subprocess.Popen(cmd, shell=True)
p.communicate()

cmd = f'mkdir {file_path}/output'
p = subprocess.Popen(cmd, shell=True)
p.communicate()

cmd = f'rm -r {file_path}/validation_output/run*'
p = subprocess.Popen(cmd, shell=True)
p.communicate()

logFile.write('-------------------------------------------\n')
logFile.write('---------------Algorithm Begin---------------\n')
beginTime = time.time()

outputPath = f'{file_path}/output/Init'
cmd = f'mkdir {outputPath}'
p = subprocess.Popen(cmd, shell=True)

startTime = time.time()
featureFile, solutionFile, instanceIndexFile = data_transfer(instanceIndexFile, solutionFile, scenario)
train_Set, test_Set = get_ins_set(featureFile, algNum, logFile)
curPortfolio = init_portfolio(train_Set, algNum, featureFile, paramFile, configurationTime, cutoffTime, outputPath,
                              logFile)
perM = init_perM_matrix(curPortfolio, test_Set, cutoffTime, algNum, testNum, outputPath, logFile)

ite = 0
while True:
    # while time.time() - startTime <= totalTime:
    ite += 1
    logFile.write(f'**********************\n====Iteration: {str(ite)} ====\n**********************\n')
    outputPath = f'{file_path}/output/Iteration{ite}'
    cmd = f'mkdir {outputPath}'
    p = subprocess.Popen(cmd, shell=True)
    p.communicate()

    contributions = calculate_contribution(perM, logFile)
    while True:
        solver_to_upgrade = contributions.index(min(contributions))
        if solver_to_upgrade in Tabu:
            contributions[solver_to_upgrade] = float('inf')
        else:
            break
    logFile.write(f'solver {solver_to_upgrade + 1} is less contribute to current portfolio\n')

    solvers = dict()
    logFile.write(f'Now we search solvers for train set {solver_to_upgrade + 1}\n')
    if fail_to_improved[solver_to_upgrade]:
        configTime = 2 * configurationTime
    else:
        configTime = configurationTime
    solvers = configuring(curPortfolio[solver_to_upgrade], featureFile, train_Set[solver_to_upgrade], paramFile,
                          outputPath, configTime, cutoffTime, AC_time, logFile)
    logFile.write(f'{AC_time} solvers were found!!!\n')
    logFile.write(f'Executing {AC_time} runs of validation\n')
    new_perM = perM.copy()
    is_changed = False
    processes = set()
    for i in range(1, AC_time + 1):
        validation_output = f'{file_path}/validation_output/run{i}'
        cmd = f'mkdir {validation_output}'
        p = subprocess.Popen(cmd, shell=True)
        p.communicate()

        insFile = f'{validation_output}/insFile'
        with open(insFile, 'w+') as f:
            f.write('\n'.join(test_Set) + '\n')
        cmd = f'python solver_validation.py {insFile} {validation_output} {cutoffTime} {testNum} {solvers[i]}'
        p = subprocess.Popen(cmd, shell=True)
        processes.add(p)

    # waiting for validation finish
    while processes:
        time.sleep(20)
        finished = [pid for pid in processes if pid.poll()
                    is not None]
        processes -= set(finished)

    for i in range(1, AC_time + 1):
        validation_output = f'{file_path}/validation_output/run{i}'
        result, mean_time = read_output(validation_output, testNum)
        logFile.write(f'Validation result of solver{i} is: \n{mean_time}\n')

        new_perM[solver_to_upgrade] = list(mean_time.values())
        new_min_total = np.nansum(np.nanmin(new_perM, axis=0))
        min_total = np.nansum(np.nanmin(perM, axis=0))
        logFile.write(f'sum value of new portfolio with solver {i} is: {new_min_total}\n')
        logFile.write(f'sum value of current portfolio is: {min_total}\n')
        if new_min_total < min_total:
            perM[solver_to_upgrade] = list(mean_time.values())
            curPortfolio[solver_to_upgrade] = solvers[i]
            is_changed = True
            logFile.write(f'better solver is found in run {i}, replace new solver to current portfolio!!!\n')
        else:
            logFile.write(f'current portfolio is better!!!\n')

    cmd = f'rm -r {file_path}/validation_output/run*'
    p = subprocess.Popen(cmd, shell=True)
    p.communicate()

    if not is_changed:
        if fail_to_improved[solver_to_upgrade]:
            Tabu.append(solver_to_upgrade)
        else:
            fail_to_improved[solver_to_upgrade] = True
        logFile.write(f'no better solvers were found!!!\n')

    logFile.write(f'fail to improved once: {fail_to_improved}\n')
    logFile.write(f'Tabu list: {Tabu}\n')

    perM_file = f"{outputPath}/perM"
    np.savetxt(perM_file, perM, delimiter=",")

    portfolio = []
    with open(f"{outputPath}/currentPortfolio", 'w+') as f:
        for key, solver in curPortfolio.items():
            solver = solver.replace('@1', f'@{key + 1}')
            portfolio.append(solver)
        portfolio = ' '.join(portfolio)
        f.write(f'{portfolio}\n')
        logFile.write(f'current portfolio is: \n{portfolio}\n')

    if len(Tabu) == algNum:
        logFile.write(f'Best portfolio is found, algorithm terminate!!!\n')
        logFile.write(f"{portfolio}\n")
        with open(f"{file_path}/output/final_portfolio", 'w+') as f:
            f.write(portfolio)
        break

if len(Tabu) < algNum:
    logFile.write(f'Total runtime is run out!!!\n')
    with open(f"{file_path}/output/final_portfolio", 'w+') as f:
        f.write(portfolio)

cmd = f'cp log.txt {file_path}/output/log.txt'
pid = subprocess.Popen(cmd, shell=True)
pid.communicate()
