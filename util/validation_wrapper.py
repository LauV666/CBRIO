#!/usr/bin/python3
'''
Parallel solver wrapper used for testing parallel/sequential solvers.
Invoke like:
python
testing_wrapper.py <testing_instance_file> <output file>
<cutoff time> <cutoff length> <seed> <param> ...
<param> : -name 'value'
'''
import os
import sys
import json
import re
from tempfile import NamedTemporaryFile
from execution import execution
from parameter_parser import parameter_parser
sys.path.append(os.path.abspath(os.path.realpath(__file__) + '/../../../'))


class Testing:
    def __init__(self):
        self._thread_to_solver = dict()
        self._thread_to_params = dict()
        self._solver_log = dict()
        self._cmds = dict()
        self._sub_process = dict()
        self._verbose = False
        self._mem_limit = 12 * 1024 * 1024 * 1024  # 12GB
        self._log_path = sys.path[0] + "/valilogs/"
        self._watcher_path = self._log_path
        self.paramFile = dict()

    def parse_args(self, argv):
        ''' parse command line arguments
            Args:
                argv: command line arguments list

        '''
        self._instance = argv[1]
        self._output_file = argv[2]
        self._cutoff_time = float(argv[3])
        self._cutoff_length = int(argv[4])
        self._random_seed = argv[5]
        self._params = argv[6:]
        self._output = ""
        # Handle spaces in instance name
        # self._instance = self._instance.replace(" ", "\ ")

        # parse params to assign solvers and params to threads
        parser = parameter_parser()
        [self._thread_to_solver, self._thread_to_params, _] = parser.parse(
            self._params)

    def __construct_cmd(self, solver_path, parameter_list):
        # for lingeling-ala
        if "lingeling-ala" in solver_path:
            cmd = solver_path + " "
            for parameter in parameter_list:
                cmd = cmd + parameter + " "
            cmd = cmd + "--seed=" + self._random_seed + " "
            cmd = cmd + self._instance + " "

            return cmd

        # for LKH
        if 'LKH' in solver_path:
            path = self._instance.rsplit('/', 2)
            if 'n' in path[2]:
                optimumFile = path[0] + '/TSP_new_optimum.json'
            else:
                optimumFile = path[0] + '/TSP_optimum.json'
            with open(optimumFile, 'r') as f:
                optimum = json.load(f)
            # with open('/home/liuwei/cluster_portfolio/clustering/output.txt', 'w') as tmp:
            tmp = NamedTemporaryFile('w+', prefix='Paramfile')
            self.paramFile[len(self.paramFile)] = tmp
            tmp.write('PROBLEM_FILE=%s\n' % self._instance)
            tmp.write('OPTIMUM=%s\n' % optimum[self._instance])
            for parameter in parameter_list:
                tmp.write(parameter[1:] + '\n')
            tmp.write('SEED=%s\n' % self._random_seed)
            tmp.flush()
            cmd = solver_path + ' ' + tmp.name

            return cmd

    def __read_output(self, runtime):
        output_line = []
        result = "TIMEOUT"
        for thread_id, log in self._solver_log.items():
            if os.path.isfile(log.name):
                if os.path.getsize(log.name) > 0:
                    log.seek(0, 0)
                    for line in log.readlines():
                        if line.startswith("s "):
                            if "UNSATISFIABLE" in line:
                                self._watcher_log.write(
                                    "\n" + str(thread_id) + ": solved\n")
                                result = "UNSAT"
                            elif "SATISFIABLE" in line:
                                self._watcher_log.write(
                                    str(thread_id) + ": solved\n")
                                result = "SAT"
                            elif "UNKNOWN" in line:
                                self._watcher_log.write(
                                    str(thread_id) + ": unsolved\n")
                            self._watcher_log.flush()

                            break
                        if line.startswith('Have hit the optimum') or \
                                line.startswith('Has hit the optimum'):
                            self._watcher_log.write(
                                str(thread_id) + ": solved\n")
                            result = "SAT"
                            break
                        if line.startswith('Successes/Runs'):
                            rrr = re.search(r'\d+', line)
                            if rrr:
                                if int(rrr.group()) > 0:
                                    result = "SAT"
                                    break

                else:
                    self._watcher_log.write(
                        str(thread_id) + ": empty log unsolved\n")
                    self._watcher_log.flush()

                # delete this tempfile
                log.close()
            else:
                print(log + "not exists")
                sys.exit()
            print(result)
        self._watcher_log.close()
        output_line = "Result for SMAC: " + result + ", " + \
                      str(runtime) + ", 0, 0, " + str(self._random_seed) + ", 0"

        return output_line

    def start(self):
        '''
        start solver
        '''
        # build watcher logs: temporary file
        self._watcher_log = NamedTemporaryFile(
            mode="w+", prefix="watcher", dir=self._watcher_path)

        for thread_id in self._thread_to_solver.keys():
            # build log files: temporary file
            self._solver_log[thread_id] = NamedTemporaryFile(
                mode="w+", prefix=("Thread" + str(thread_id) + "solverLog"),
                dir=self._log_path)

            self._cmds[thread_id] = self.__construct_cmd(
                self._thread_to_solver[thread_id],
                self._thread_to_params[thread_id]) + \
                                    " >& " + self._solver_log[thread_id].name
        # call execution wrapper

        exe = execution(self._cmds, self._cutoff_time,
                        self._mem_limit, self._watcher_log,
                        self._verbose)

        runtime = exe.run()

        with open(self._output_file, "w") as f:
            f.write(self.__read_output(runtime))
            f.flush()


if __name__ == "__main__":
    Testing = Testing()
    Testing.parse_args(sys.argv)
    Testing.start()
    if Testing.paramFile:
        for k, v in Testing.paramFile.items():
            v.close()
