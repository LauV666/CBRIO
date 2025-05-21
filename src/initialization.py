import os
import json
import time
import glob
import random
import subprocess
import pandas as pd
import numpy as np
from configuring import *
from utils import read_output

file_path = os.path.abspath((__file__) + '/../..')


def feature_compute(instances, outpath, scenario):
    running_tasks = 0
    sub_process = set()
    for i, ins in enumerate(instances):
        while True:
            if running_tasks >= 10:
                time.sleep(0.1)
                finished = [pid for pid in sub_process if pid.poll() is not None]
                sub_process -= set(finished)
                running_tasks = len(sub_process)
                continue
            else:
                outFile = f'{outpath}/feature_{i + 1}'
                if scenario == 'SAT':
                    cmd = f'{file_path}/util/features -base -unit -sp -dia -cl -lobjois {ins} {outFile}'
                    sub_process.add(subprocess.Popen(cmd, shell=True))
                    running_tasks = len(sub_process)
                elif scenario == 'TSP':
                    cmd = f'python {file_path}/util/tsp_feature.py {ins} {outFile}'
                    sub_process.add(subprocess.Popen(cmd, shell=True))
                    running_tasks = len(sub_process)
                break

    while sub_process:
        time.sleep(1)
        print(f'Still {len(sub_process)} feature-computing process not exits')
        finished = [pid for pid in sub_process if pid.poll() is not None]
        sub_process -= set(finished)


def data_transfer(instanceIndexFile, solutionFile, scenario):
    trainingIns_path = f"{file_path}/output/trainingIns"
    cmd = f"mkdir {trainingIns_path}"
    p = subprocess.Popen(cmd, shell=True)
    p.communicate()

    with open(instanceIndexFile, 'r') as f:
        instances = f.read().strip().replace('\r', '').split('\n')

    newInstances = []
    for i, ins in enumerate(instances):
        cmd = f'cp {ins} {trainingIns_path}/{i + 1}'
        subprocess.check_output(cmd, shell=True)
        newInstances.append(f'{trainingIns_path}/{i + 1}')

    with open(f'{file_path}/output/training_instances', 'w+') as f:
        for ins in newInstances:
            f.write(f'{ins}\n')
    instanceIndexFile = f'{file_path}/output/training_instances'

    outpath = f'{file_path}/output'
    feature_compute(newInstances, outpath, scenario)

    featureFile = f'{file_path}/output/instance_feature'
    with open(featureFile, 'w+') as f:
        for i, ins in enumerate(newInstances):
            outLine = f'{ins},'
            outFile = f'{outpath}/feature_{i + 1}'
            with open(outFile, 'r') as sf:
                lines = sf.read().strip().split('\n')
                if i == 0:
                    f.write(f'instance,{lines[0]}\n')
                outLine += (lines[1] + ',')
                outLine = outLine.strip(',') + '\n'
                f.write(outLine)
                os.remove(outFile)

    if solutionFile is not None:
        with open(solutionFile, 'r') as f:
            optimum = json.load(f)
        newOptimum = dict()
        for i, ins in enumerate(instances):
            newOptimum[newInstances[i].replace('"', '')] = optimum[ins]
        solutionFile = f'{file_path}/output/TSP_optimum.json'
        with open(solutionFile, 'w+') as f:
            json.dump(newOptimum, f)

    return featureFile, solutionFile, instanceIndexFile


def init_portfolio(train_Set, algNum, featureFile, paramFile, configurationTime, cutoffTime, outputPath, logFile):
    logFile.write(f'-------Running configuration process to search initial portfolio--------\n')
    existing_solver = ''
    curPortfolio = dict()
    for runNum in range(algNum):
        logFile.write(f'Now we search solvers for train set {runNum + 1}\n')
        output = f'{outputPath}/run{runNum + 1}'
        cmd = f'mkdir {output}'
        p = subprocess.Popen(cmd, shell=True)
        p.communicate()
        ins_file = f'{output}/train'
        with open(ins_file, 'w+') as f:
            ins = '\n'.join(train_Set[runNum])
            f.write(ins)
        scenario_file(cutoffTime, ins_file, featureFile, paramFile, output)

    runs = range(1, algNum + 1)
    run(runs, configurationTime, None, outputPath, logFile)
    configs = gathering(algNum, outputPath)
    for i in range(1,algNum+1):
        existing_solver = existing_solver + ' ' + configs[i].replace('@1', f'@{i}')
        curPortfolio[i-1] = configs[i]
    logFile.write(f'Initial portfolio was found!!!\n')
    logFile.write(f'{existing_solver}\n')
    with open(f"{outputPath}/currentPortfolio", 'w+') as f:
        f.write(f'{existing_solver}\n')

    return curPortfolio


def init_perM_matrix(curPortfolio, test_Set, cutoffTime, k, testNum, outputPath, logFile):
    logFile.write(f'Run each solver on test set to construct performance metrix\n')
    output = f'{outputPath}/test'
    cmd = f'mkdir {output}'
    p = subprocess.Popen(cmd, shell=True)
    p.communicate()

    perM = np.zeros((k, len(test_Set))) * np.nan
    processes = set()
    for key, solver in curPortfolio.items():
        result_path = f'{output}/solver{key + 1}'
        cmd = f'mkdir {result_path}'
        p = subprocess.Popen(cmd, shell=True)
        p.communicate()

        insFile = f'{result_path}/insFile'
        with open(insFile, 'w+') as f:
            f.write('\n'.join(test_Set) + '\n')
        cmd = f'python solver_validation.py {insFile} {result_path} {cutoffTime} {testNum} {solver}'
        p = subprocess.Popen(cmd, shell=True)
        processes.add(p)

    # waiting for validation finish
    while processes:
        time.sleep(20)
        finished = [pid for pid in processes if pid.poll()
                    is not None]
        processes -= set(finished)

    for i in range(k):
        result_path = f'{output}/solver{i + 1}'
        result, mean_time = read_output(result_path, testNum)
        perM[i] = list(mean_time.values())

    perM_file = f'{outputPath}/perM'
    np.savetxt(perM_file, perM, delimiter=",")
    logFile.write(f'performance metrix: \n{str(perM)}\n')

    return perM


# def init_portfolio(curPortfolio, train_Set, algNum, featureFile, paramFile, configurationTime, cutoffTime, AC_time,
#                    testNum, outputPath, logFile):
#     existing_solver = ''
#     logFile.write(f'-------Running configuration process to search initial portfolio--------\n')
#     initialInc = None
#     for i in range(algNum):
#         logFile.write(f'Now we search solvers for train set {i + 1}\n')
#         output = f'{outputPath}/solvers{i + 1}'
#         cmd = f'mkdir {output}'
#         p = subprocess.Popen(cmd, shell=True)
#         p.communicate()
#         solvers = configuring(initialInc, featureFile, train_Set[i], paramFile, output, configurationTime, cutoffTime,
#                               AC_time, logFile)
#         logFile.write(f'{AC_time} solvers were found for train set {i + 1}!!!\n')
#         logFile.write(f'Evaluate each solver to find the best\n')
#         results = []
#         testIns = train_Set[i]
#         for j in range(1, AC_time + 1):
#             validation_output = f'{file_path}/validation_output/run{j}'
#             cmd = f'mkdir {validation_output}'
#             p = subprocess.Popen(cmd, shell=True)
#             p.communicate()
#             solver = solvers[j]
#             result, mean_time = validation(solver, testIns, cutoffTime, validation_output, testNum, 0)
#             results.append(result)
#             logFile.write(f'Validation result of solver found in run {j} is: {result}\n')
#         index = results.index(min(results)) + 1
#         curPortfolio[i] = solvers[index]
#         existing_solver = existing_solver + ' ' + solvers[index].replace('@1', f'@{i + 1}')
#         logFile.write(f'Best solver for train set {i + 1} is found in run {index}!!!\n')
#         cmd = f'rm -r {file_path}/validation_output/run*'
#         p = subprocess.Popen(cmd, shell=True)
#         p.communicate()
#
#     logFile.write(f'Initial portfolio was found!!!\n')
#     logFile.write(f'{existing_solver}\n')
#     portfolio = []
#     with open(f"{outputPath}/currentPortfolio", 'w+') as f:
#         for key, solver in curPortfolio.items():
#             solver = solver.replace('@1', f'@{key + 1}')
#             portfolio.append(solver)
#         portfolio = ' '.join(portfolio)
#         f.write(f'{portfolio} ')
#
#     return curPortfolio
# trainIns = [['/home/liuwei/cluster1/output/trainingIns/238', '/home/liuwei/cluster1/output/trainingIns/203',
#              '/home/liuwei/cluster1/output/trainingIns/380', '/home/liuwei/cluster1/output/trainingIns/156',
#              '/home/liuwei/cluster1/output/trainingIns/368', '/home/liuwei/cluster1/output/trainingIns/493',
#              '/home/liuwei/cluster1/output/trainingIns/391', '/home/liuwei/cluster1/output/trainingIns/423',
#              '/home/liuwei/cluster1/output/trainingIns/14', '/home/liuwei/cluster1/output/trainingIns/78',
#              '/home/liuwei/cluster1/output/trainingIns/206', '/home/liuwei/cluster1/output/trainingIns/158',
#              '/home/liuwei/cluster1/output/trainingIns/177', '/home/liuwei/cluster1/output/trainingIns/179',
#              '/home/liuwei/cluster1/output/trainingIns/120', '/home/liuwei/cluster1/output/trainingIns/497',
#              '/home/liuwei/cluster1/output/trainingIns/326', '/home/liuwei/cluster1/output/trainingIns/452',
#              '/home/liuwei/cluster1/output/trainingIns/139', '/home/liuwei/cluster1/output/trainingIns/279',
#              '/home/liuwei/cluster1/output/trainingIns/370', '/home/liuwei/cluster1/output/trainingIns/298',
#              '/home/liuwei/cluster1/output/trainingIns/427', '/home/liuwei/cluster1/output/trainingIns/109',
#              '/home/liuwei/cluster1/output/trainingIns/9', '/home/liuwei/cluster1/output/trainingIns/323',
#              '/home/liuwei/cluster1/output/trainingIns/439', '/home/liuwei/cluster1/output/trainingIns/400',
#              '/home/liuwei/cluster1/output/trainingIns/151', '/home/liuwei/cluster1/output/trainingIns/79',
#              '/home/liuwei/cluster1/output/trainingIns/24', '/home/liuwei/cluster1/output/trainingIns/447',
#              '/home/liuwei/cluster1/output/trainingIns/414', '/home/liuwei/cluster1/output/trainingIns/469',
#              '/home/liuwei/cluster1/output/trainingIns/346', '/home/liuwei/cluster1/output/trainingIns/306',
#              '/home/liuwei/cluster1/output/trainingIns/126', '/home/liuwei/cluster1/output/trainingIns/56',
#              '/home/liuwei/cluster1/output/trainingIns/363', '/home/liuwei/cluster1/output/trainingIns/59',
#              '/home/liuwei/cluster1/output/trainingIns/372', '/home/liuwei/cluster1/output/trainingIns/407',
#              '/home/liuwei/cluster1/output/trainingIns/309', '/home/liuwei/cluster1/output/trainingIns/29',
#              '/home/liuwei/cluster1/output/trainingIns/377', '/home/liuwei/cluster1/output/trainingIns/428',
#              '/home/liuwei/cluster1/output/trainingIns/482', '/home/liuwei/cluster1/output/trainingIns/392',
#              '/home/liuwei/cluster1/output/trainingIns/2', '/home/liuwei/cluster1/output/trainingIns/322',
#              '/home/liuwei/cluster1/output/trainingIns/161', '/home/liuwei/cluster1/output/trainingIns/495',
#              '/home/liuwei/cluster1/output/trainingIns/148', '/home/liuwei/cluster1/output/trainingIns/255',
#              '/home/liuwei/cluster1/output/trainingIns/376', '/home/liuwei/cluster1/output/trainingIns/230',
#              '/home/liuwei/cluster1/output/trainingIns/93', '/home/liuwei/cluster1/output/trainingIns/208',
#              '/home/liuwei/cluster1/output/trainingIns/329', '/home/liuwei/cluster1/output/trainingIns/163',
#              '/home/liuwei/cluster1/output/trainingIns/418', '/home/liuwei/cluster1/output/trainingIns/71',
#              '/home/liuwei/cluster1/output/trainingIns/472', '/home/liuwei/cluster1/output/trainingIns/194',
#              '/home/liuwei/cluster1/output/trainingIns/429', '/home/liuwei/cluster1/output/trainingIns/246',
#              '/home/liuwei/cluster1/output/trainingIns/7', '/home/liuwei/cluster1/output/trainingIns/321',
#              '/home/liuwei/cluster1/output/trainingIns/374', '/home/liuwei/cluster1/output/trainingIns/494',
#              '/home/liuwei/cluster1/output/trainingIns/382', '/home/liuwei/cluster1/output/trainingIns/91',
#              '/home/liuwei/cluster1/output/trainingIns/258', '/home/liuwei/cluster1/output/trainingIns/209',
#              '/home/liuwei/cluster1/output/trainingIns/11', '/home/liuwei/cluster1/output/trainingIns/117',
#              '/home/liuwei/cluster1/output/trainingIns/54', '/home/liuwei/cluster1/output/trainingIns/406',
#              '/home/liuwei/cluster1/output/trainingIns/463', '/home/liuwei/cluster1/output/trainingIns/424',
#              '/home/liuwei/cluster1/output/trainingIns/125', '/home/liuwei/cluster1/output/trainingIns/37',
#              '/home/liuwei/cluster1/output/trainingIns/233', '/home/liuwei/cluster1/output/trainingIns/141',
#              '/home/liuwei/cluster1/output/trainingIns/399', '/home/liuwei/cluster1/output/trainingIns/118',
#              '/home/liuwei/cluster1/output/trainingIns/143', '/home/liuwei/cluster1/output/trainingIns/278',
#              '/home/liuwei/cluster1/output/trainingIns/367', '/home/liuwei/cluster1/output/trainingIns/22',
#              '/home/liuwei/cluster1/output/trainingIns/85', '/home/liuwei/cluster1/output/trainingIns/470',
#              '/home/liuwei/cluster1/output/trainingIns/259', '/home/liuwei/cluster1/output/trainingIns/132',
#              '/home/liuwei/cluster1/output/trainingIns/150', '/home/liuwei/cluster1/output/trainingIns/70',
#              '/home/liuwei/cluster1/output/trainingIns/269', '/home/liuwei/cluster1/output/trainingIns/446',
#              '/home/liuwei/cluster1/output/trainingIns/408', '/home/liuwei/cluster1/output/trainingIns/405']
#     , ['/home/liuwei/cluster1/output/trainingIns/289', '/home/liuwei/cluster1/output/trainingIns/207',
#        '/home/liuwei/cluster1/output/trainingIns/411', '/home/liuwei/cluster1/output/trainingIns/438',
#        '/home/liuwei/cluster1/output/trainingIns/224', '/home/liuwei/cluster1/output/trainingIns/413',
#        '/home/liuwei/cluster1/output/trainingIns/496', '/home/liuwei/cluster1/output/trainingIns/201',
#        '/home/liuwei/cluster1/output/trainingIns/225', '/home/liuwei/cluster1/output/trainingIns/402',
#        '/home/liuwei/cluster1/output/trainingIns/45', '/home/liuwei/cluster1/output/trainingIns/256',
#        '/home/liuwei/cluster1/output/trainingIns/425', '/home/liuwei/cluster1/output/trainingIns/154',
#        '/home/liuwei/cluster1/output/trainingIns/232', '/home/liuwei/cluster1/output/trainingIns/96',
#        '/home/liuwei/cluster1/output/trainingIns/479', '/home/liuwei/cluster1/output/trainingIns/42',
#        '/home/liuwei/cluster1/output/trainingIns/415', '/home/liuwei/cluster1/output/trainingIns/130',
#        '/home/liuwei/cluster1/output/trainingIns/195', '/home/liuwei/cluster1/output/trainingIns/394',
#        '/home/liuwei/cluster1/output/trainingIns/389', '/home/liuwei/cluster1/output/trainingIns/176',
#        '/home/liuwei/cluster1/output/trainingIns/345', '/home/liuwei/cluster1/output/trainingIns/396',
#        '/home/liuwei/cluster1/output/trainingIns/244', '/home/liuwei/cluster1/output/trainingIns/266',
#        '/home/liuwei/cluster1/output/trainingIns/112', '/home/liuwei/cluster1/output/trainingIns/211',
#        '/home/liuwei/cluster1/output/trainingIns/189', '/home/liuwei/cluster1/output/trainingIns/197',
#        '/home/liuwei/cluster1/output/trainingIns/430', '/home/liuwei/cluster1/output/trainingIns/308',
#        '/home/liuwei/cluster1/output/trainingIns/386', '/home/liuwei/cluster1/output/trainingIns/103',
#        '/home/liuwei/cluster1/output/trainingIns/43', '/home/liuwei/cluster1/output/trainingIns/273',
#        '/home/liuwei/cluster1/output/trainingIns/223', '/home/liuwei/cluster1/output/trainingIns/364',
#        '/home/liuwei/cluster1/output/trainingIns/333', '/home/liuwei/cluster1/output/trainingIns/488',
#        '/home/liuwei/cluster1/output/trainingIns/184', '/home/liuwei/cluster1/output/trainingIns/277',
#        '/home/liuwei/cluster1/output/trainingIns/433', '/home/liuwei/cluster1/output/trainingIns/119',
#        '/home/liuwei/cluster1/output/trainingIns/356', '/home/liuwei/cluster1/output/trainingIns/481',
#        '/home/liuwei/cluster1/output/trainingIns/473', '/home/liuwei/cluster1/output/trainingIns/199',
#        '/home/liuwei/cluster1/output/trainingIns/173', '/home/liuwei/cluster1/output/trainingIns/417',
#        '/home/liuwei/cluster1/output/trainingIns/169', '/home/liuwei/cluster1/output/trainingIns/312',
#        '/home/liuwei/cluster1/output/trainingIns/66', '/home/liuwei/cluster1/output/trainingIns/361',
#        '/home/liuwei/cluster1/output/trainingIns/124', '/home/liuwei/cluster1/output/trainingIns/215',
#        '/home/liuwei/cluster1/output/trainingIns/461', '/home/liuwei/cluster1/output/trainingIns/487',
#        '/home/liuwei/cluster1/output/trainingIns/477', '/home/liuwei/cluster1/output/trainingIns/152',
#        '/home/liuwei/cluster1/output/trainingIns/157', '/home/liuwei/cluster1/output/trainingIns/20',
#        '/home/liuwei/cluster1/output/trainingIns/229', '/home/liuwei/cluster1/output/trainingIns/58',
#        '/home/liuwei/cluster1/output/trainingIns/160', '/home/liuwei/cluster1/output/trainingIns/264',
#        '/home/liuwei/cluster1/output/trainingIns/174', '/home/liuwei/cluster1/output/trainingIns/167',
#        '/home/liuwei/cluster1/output/trainingIns/99', '/home/liuwei/cluster1/output/trainingIns/498',
#        '/home/liuwei/cluster1/output/trainingIns/247', '/home/liuwei/cluster1/output/trainingIns/129',
#        '/home/liuwei/cluster1/output/trainingIns/98', '/home/liuwei/cluster1/output/trainingIns/295',
#        '/home/liuwei/cluster1/output/trainingIns/5', '/home/liuwei/cluster1/output/trainingIns/462',
#        '/home/liuwei/cluster1/output/trainingIns/270', '/home/liuwei/cluster1/output/trainingIns/307',
#        '/home/liuwei/cluster1/output/trainingIns/390', '/home/liuwei/cluster1/output/trainingIns/352',
#        '/home/liuwei/cluster1/output/trainingIns/388', '/home/liuwei/cluster1/output/trainingIns/328',
#        '/home/liuwei/cluster1/output/trainingIns/334', '/home/liuwei/cluster1/output/trainingIns/239',
#        '/home/liuwei/cluster1/output/trainingIns/293', '/home/liuwei/cluster1/output/trainingIns/136',
#        '/home/liuwei/cluster1/output/trainingIns/464', '/home/liuwei/cluster1/output/trainingIns/311',
#        '/home/liuwei/cluster1/output/trainingIns/122', '/home/liuwei/cluster1/output/trainingIns/220',
#        '/home/liuwei/cluster1/output/trainingIns/213', '/home/liuwei/cluster1/output/trainingIns/378',
#        '/home/liuwei/cluster1/output/trainingIns/41', '/home/liuwei/cluster1/output/trainingIns/317',
#        '/home/liuwei/cluster1/output/trainingIns/300', '/home/liuwei/cluster1/output/trainingIns/128',
#        '/home/liuwei/cluster1/output/trainingIns/55', '/home/liuwei/cluster1/output/trainingIns/499']
#     , ['/home/liuwei/cluster1/output/trainingIns/476', '/home/liuwei/cluster1/output/trainingIns/359',
#        '/home/liuwei/cluster1/output/trainingIns/100', '/home/liuwei/cluster1/output/trainingIns/245',
#        '/home/liuwei/cluster1/output/trainingIns/33', '/home/liuwei/cluster1/output/trainingIns/17',
#        '/home/liuwei/cluster1/output/trainingIns/460', '/home/liuwei/cluster1/output/trainingIns/196',
#        '/home/liuwei/cluster1/output/trainingIns/10', '/home/liuwei/cluster1/output/trainingIns/63',
#        '/home/liuwei/cluster1/output/trainingIns/162', '/home/liuwei/cluster1/output/trainingIns/186',
#        '/home/liuwei/cluster1/output/trainingIns/304', '/home/liuwei/cluster1/output/trainingIns/422',
#        '/home/liuwei/cluster1/output/trainingIns/260', '/home/liuwei/cluster1/output/trainingIns/40',
#        '/home/liuwei/cluster1/output/trainingIns/205', '/home/liuwei/cluster1/output/trainingIns/34',
#        '/home/liuwei/cluster1/output/trainingIns/237', '/home/liuwei/cluster1/output/trainingIns/164',
#        '/home/liuwei/cluster1/output/trainingIns/292', '/home/liuwei/cluster1/output/trainingIns/343',
#        '/home/liuwei/cluster1/output/trainingIns/468', '/home/liuwei/cluster1/output/trainingIns/451',
#        '/home/liuwei/cluster1/output/trainingIns/21', '/home/liuwei/cluster1/output/trainingIns/178',
#        '/home/liuwei/cluster1/output/trainingIns/81', '/home/liuwei/cluster1/output/trainingIns/305',
#        '/home/liuwei/cluster1/output/trainingIns/62', '/home/liuwei/cluster1/output/trainingIns/86',
#        '/home/liuwei/cluster1/output/trainingIns/80', '/home/liuwei/cluster1/output/trainingIns/290',
#        '/home/liuwei/cluster1/output/trainingIns/465', '/home/liuwei/cluster1/output/trainingIns/301',
#        '/home/liuwei/cluster1/output/trainingIns/168', '/home/liuwei/cluster1/output/trainingIns/131',
#        '/home/liuwei/cluster1/output/trainingIns/108', '/home/liuwei/cluster1/output/trainingIns/212',
#        '/home/liuwei/cluster1/output/trainingIns/276', '/home/liuwei/cluster1/output/trainingIns/248',
#        '/home/liuwei/cluster1/output/trainingIns/454', '/home/liuwei/cluster1/output/trainingIns/315',
#        '/home/liuwei/cluster1/output/trainingIns/228', '/home/liuwei/cluster1/output/trainingIns/28',
#        '/home/liuwei/cluster1/output/trainingIns/193', '/home/liuwei/cluster1/output/trainingIns/226',
#        '/home/liuwei/cluster1/output/trainingIns/437', '/home/liuwei/cluster1/output/trainingIns/121',
#        '/home/liuwei/cluster1/output/trainingIns/153', '/home/liuwei/cluster1/output/trainingIns/445',
#        '/home/liuwei/cluster1/output/trainingIns/395', '/home/liuwei/cluster1/output/trainingIns/166',
#        '/home/liuwei/cluster1/output/trainingIns/294', '/home/liuwei/cluster1/output/trainingIns/275',
#        '/home/liuwei/cluster1/output/trainingIns/403', '/home/liuwei/cluster1/output/trainingIns/432',
#        '/home/liuwei/cluster1/output/trainingIns/27', '/home/liuwei/cluster1/output/trainingIns/310',
#        '/home/liuwei/cluster1/output/trainingIns/253', '/home/liuwei/cluster1/output/trainingIns/231',
#        '/home/liuwei/cluster1/output/trainingIns/115', '/home/liuwei/cluster1/output/trainingIns/90',
#        '/home/liuwei/cluster1/output/trainingIns/319', '/home/liuwei/cluster1/output/trainingIns/6',
#        '/home/liuwei/cluster1/output/trainingIns/135', '/home/liuwei/cluster1/output/trainingIns/192',
#        '/home/liuwei/cluster1/output/trainingIns/351', '/home/liuwei/cluster1/output/trainingIns/8',
#        '/home/liuwei/cluster1/output/trainingIns/61', '/home/liuwei/cluster1/output/trainingIns/449',
#        '/home/liuwei/cluster1/output/trainingIns/234', '/home/liuwei/cluster1/output/trainingIns/19',
#        '/home/liuwei/cluster1/output/trainingIns/357', '/home/liuwei/cluster1/output/trainingIns/419',
#        '/home/liuwei/cluster1/output/trainingIns/316', '/home/liuwei/cluster1/output/trainingIns/221',
#        '/home/liuwei/cluster1/output/trainingIns/489', '/home/liuwei/cluster1/output/trainingIns/182',
#        '/home/liuwei/cluster1/output/trainingIns/254', '/home/liuwei/cluster1/output/trainingIns/340',
#        '/home/liuwei/cluster1/output/trainingIns/190', '/home/liuwei/cluster1/output/trainingIns/137',
#        '/home/liuwei/cluster1/output/trainingIns/339', '/home/liuwei/cluster1/output/trainingIns/291',
#        '/home/liuwei/cluster1/output/trainingIns/74', '/home/liuwei/cluster1/output/trainingIns/344',
#        '/home/liuwei/cluster1/output/trainingIns/353', '/home/liuwei/cluster1/output/trainingIns/431',
#        '/home/liuwei/cluster1/output/trainingIns/140', '/home/liuwei/cluster1/output/trainingIns/420',
#        '/home/liuwei/cluster1/output/trainingIns/325', '/home/liuwei/cluster1/output/trainingIns/252',
#        '/home/liuwei/cluster1/output/trainingIns/466', '/home/liuwei/cluster1/output/trainingIns/97',
#        '/home/liuwei/cluster1/output/trainingIns/15', '/home/liuwei/cluster1/output/trainingIns/443',
#        '/home/liuwei/cluster1/output/trainingIns/251', '/home/liuwei/cluster1/output/trainingIns/355',
#        '/home/liuwei/cluster1/output/trainingIns/401', '/home/liuwei/cluster1/output/trainingIns/52']
#     , ['/home/liuwei/cluster1/output/trainingIns/397', '/home/liuwei/cluster1/output/trainingIns/32',
#        '/home/liuwei/cluster1/output/trainingIns/283', '/home/liuwei/cluster1/output/trainingIns/82',
#        '/home/liuwei/cluster1/output/trainingIns/271', '/home/liuwei/cluster1/output/trainingIns/134',
#        '/home/liuwei/cluster1/output/trainingIns/478', '/home/liuwei/cluster1/output/trainingIns/280',
#        '/home/liuwei/cluster1/output/trainingIns/171', '/home/liuwei/cluster1/output/trainingIns/75',
#        '/home/liuwei/cluster1/output/trainingIns/444', '/home/liuwei/cluster1/output/trainingIns/338',
#        '/home/liuwei/cluster1/output/trainingIns/57', '/home/liuwei/cluster1/output/trainingIns/191',
#        '/home/liuwei/cluster1/output/trainingIns/341', '/home/liuwei/cluster1/output/trainingIns/485',
#        '/home/liuwei/cluster1/output/trainingIns/457', '/home/liuwei/cluster1/output/trainingIns/107',
#        '/home/liuwei/cluster1/output/trainingIns/448', '/home/liuwei/cluster1/output/trainingIns/170',
#        '/home/liuwei/cluster1/output/trainingIns/267', '/home/liuwei/cluster1/output/trainingIns/106',
#        '/home/liuwei/cluster1/output/trainingIns/49', '/home/liuwei/cluster1/output/trainingIns/172',
#        '/home/liuwei/cluster1/output/trainingIns/26', '/home/liuwei/cluster1/output/trainingIns/142',
#        '/home/liuwei/cluster1/output/trainingIns/302', '/home/liuwei/cluster1/output/trainingIns/87',
#        '/home/liuwei/cluster1/output/trainingIns/348', '/home/liuwei/cluster1/output/trainingIns/393',
#        '/home/liuwei/cluster1/output/trainingIns/159', '/home/liuwei/cluster1/output/trainingIns/373',
#        '/home/liuwei/cluster1/output/trainingIns/268', '/home/liuwei/cluster1/output/trainingIns/227',
#        '/home/liuwei/cluster1/output/trainingIns/105', '/home/liuwei/cluster1/output/trainingIns/77',
#        '/home/liuwei/cluster1/output/trainingIns/204', '/home/liuwei/cluster1/output/trainingIns/332',
#        '/home/liuwei/cluster1/output/trainingIns/102', '/home/liuwei/cluster1/output/trainingIns/123',
#        '/home/liuwei/cluster1/output/trainingIns/263', '/home/liuwei/cluster1/output/trainingIns/398',
#        '/home/liuwei/cluster1/output/trainingIns/440', '/home/liuwei/cluster1/output/trainingIns/475',
#        '/home/liuwei/cluster1/output/trainingIns/25', '/home/liuwei/cluster1/output/trainingIns/261',
#        '/home/liuwei/cluster1/output/trainingIns/113', '/home/liuwei/cluster1/output/trainingIns/409',
#        '/home/liuwei/cluster1/output/trainingIns/416', '/home/liuwei/cluster1/output/trainingIns/68',
#        '/home/liuwei/cluster1/output/trainingIns/483', '/home/liuwei/cluster1/output/trainingIns/324',
#        '/home/liuwei/cluster1/output/trainingIns/23', '/home/liuwei/cluster1/output/trainingIns/274',
#        '/home/liuwei/cluster1/output/trainingIns/486', '/home/liuwei/cluster1/output/trainingIns/53',
#        '/home/liuwei/cluster1/output/trainingIns/480', '/home/liuwei/cluster1/output/trainingIns/453',
#        '/home/liuwei/cluster1/output/trainingIns/31', '/home/liuwei/cluster1/output/trainingIns/95',
#        '/home/liuwei/cluster1/output/trainingIns/327', '/home/liuwei/cluster1/output/trainingIns/73',
#        '/home/liuwei/cluster1/output/trainingIns/385', '/home/liuwei/cluster1/output/trainingIns/149',
#        '/home/liuwei/cluster1/output/trainingIns/362', '/home/liuwei/cluster1/output/trainingIns/436',
#        '/home/liuwei/cluster1/output/trainingIns/241', '/home/liuwei/cluster1/output/trainingIns/181',
#        '/home/liuwei/cluster1/output/trainingIns/350', '/home/liuwei/cluster1/output/trainingIns/257',
#        '/home/liuwei/cluster1/output/trainingIns/88', '/home/liuwei/cluster1/output/trainingIns/69',
#        '/home/liuwei/cluster1/output/trainingIns/262', '/home/liuwei/cluster1/output/trainingIns/426',
#        '/home/liuwei/cluster1/output/trainingIns/44', '/home/liuwei/cluster1/output/trainingIns/16',
#        '/home/liuwei/cluster1/output/trainingIns/89', '/home/liuwei/cluster1/output/trainingIns/318',
#        '/home/liuwei/cluster1/output/trainingIns/365', '/home/liuwei/cluster1/output/trainingIns/287',
#        '/home/liuwei/cluster1/output/trainingIns/342', '/home/liuwei/cluster1/output/trainingIns/18',
#        '/home/liuwei/cluster1/output/trainingIns/467', '/home/liuwei/cluster1/output/trainingIns/404',
#        '/home/liuwei/cluster1/output/trainingIns/441', '/home/liuwei/cluster1/output/trainingIns/146',
#        '/home/liuwei/cluster1/output/trainingIns/110', '/home/liuwei/cluster1/output/trainingIns/284',
#        '/home/liuwei/cluster1/output/trainingIns/133', '/home/liuwei/cluster1/output/trainingIns/147',
#        '/home/liuwei/cluster1/output/trainingIns/286', '/home/liuwei/cluster1/output/trainingIns/165',
#        '/home/liuwei/cluster1/output/trainingIns/210', '/home/liuwei/cluster1/output/trainingIns/336',
#        '/home/liuwei/cluster1/output/trainingIns/491', '/home/liuwei/cluster1/output/trainingIns/46',
#        '/home/liuwei/cluster1/output/trainingIns/285', '/home/liuwei/cluster1/output/trainingIns/187',
#        '/home/liuwei/cluster1/output/trainingIns/240', '/home/liuwei/cluster1/output/trainingIns/375']
#             ]
# algNum = 4
# featureFile = '/home/liuwei/cluster1/output/instance_feature'
# paramFile = '/home/liuwei/cluster1/Solver/paramfile/Single_lingeling_ala_pcs.txt'
# configurationTime = 30
# cutoffTime = 1
# outputPath = '/home/liuwei/cluster1/output/Init'
# logFile = open('/home/liuwei/cluster1/src/output.txt', 'w')
# configs = init_portfolio(trainIns, algNum, featureFile, paramFile, configurationTime, cutoffTime, outputPath, logFile)
# print(configs)
