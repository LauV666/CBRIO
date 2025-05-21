import os
import time
import sys
import psutil

file_path = os.path.abspath(__file__ + '/../..')


def start_validation(solver, instances, seeds, cutoffTime, testNum, outout, cutoff_length=0):
    for j in range(testNum):
        for i, instance in enumerate(instances):
            seed = int(seeds.pop(0))
            output_file = f'{outout}/run{j + 1}_Ins{i + 1}_Seed{seed}'
            cmd = f'python {file_path}/util/validation_wrapper.py {instance} {output_file} {cutoffTime} {cutoff_length} {seed} {solver}'
            PID = psutil.Popen(cmd, shell=True)
            stdOut = PID.communicate()[0]


if __name__ == "__main__":
    insFile = sys.argv[1]
    output = sys.argv[2]
    cutoff_time = int(sys.argv[3])
    testNum = int(sys.argv[4])
    solver = sys.argv[5:]
    solver = ' '.join(solver)

    with open(insFile, "r") as FILE:
        instances = FILE.read().strip().replace('\r', '').split('\n')
    seed_index_file = (file_path + "/validation_output/seed_index.txt")
    with open(seed_index_file, "r") as FILE:
        seeds = FILE.read().strip().split()

    start_validation(solver, instances, seeds, cutoff_time, testNum, output)
