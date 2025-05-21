#!/usr/bin/python3
# change solver to full solver
import sys
import subprocess
import os
import re

if __name__ == "__main__":
    params = ' '.join(sys.argv[6:])
    sys.argv[1] = '"' + sys.argv[1] + '"'
    newparams = ' '.join(sys.argv[1:6]) + ' ' + params
    cmd = ('python ' + os.path.abspath(
        os.path.realpath(__file__) + '/../../util/parallel_solver_wrapper.py') + ' %s') % newparams
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, shell=True)
    print(p.communicate()[0].decode('utf-8'))

