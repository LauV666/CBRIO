import os
import numpy as np


def calculate_contribution(perM, logFile):
    # Step 1: Compute total minimum sum across all instances
    min_total = np.nansum(np.nanmin(perM, axis=0))  # Total minimum sum

    # Step 2: Compute minimum sum excluding each solver
    min_sum = []  # List to store min sums for each solver exclusion
    for i in range(perM.shape[0]):
        # Remove row i and compute column-wise minimum
        reduced_matrix = np.delete(perM, i, axis=0)  # Remove the i-th row
        min_sum_excluding_i = np.nansum(np.nanmin(reduced_matrix, axis=0))  # Min sum excluding solver i
        min_sum.append(float(min_sum_excluding_i))

    # Step 3: Calculate contributions
    contributions = [float(min_sum_value - min_total) for min_sum_value in min_sum]

    logFile.write(f'total runtime of current portfolio: {min_total}\n')
    logFile.write(f'runtime of portfolio excluding each solver: {min_sum}\n')
    logFile.write(f'contributions: {contributions}\n')

    return contributions


def read_output(validation_output, testNum, punish=10):
    mean_time = {}
    fileList = os.listdir(validation_output)
    for f in fileList:
        if 'run' in f:
            begin = f.find('s')
            end = f.find('S') - 1
            ins_index = int(f[begin + 1: end])
            with open(f'{validation_output}/{f}', 'r') as file:
                outPut = file.read().strip()
                values = outPut[outPut.find(
                    ':') + 1:].strip().replace(' ', '').split(',')
            (result, runtime) = (values[0], float(values[1]))
            if 'TIMEOUT' in result:
                runtime = runtime * punish
            try:
                mean_time[ins_index] = runtime + mean_time[ins_index]
            except:
                mean_time[ins_index] = runtime

    for i, mean in mean_time.items():
        mean_time[i] = mean / testNum
    result = sum(mean_time.values())

    return result, mean_time