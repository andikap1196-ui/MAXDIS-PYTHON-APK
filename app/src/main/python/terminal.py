import sys
import builtins
from java import jclass

TerminalIO = jclass("id.andika.maxdispython.TerminalIO")
import os

# Database dan backup disimpan di folder internal aplikasi.
os.chdir(str(TerminalIO.getAppFilesDir()))

class Output:
    def write(self, text):
        if text:
            TerminalIO.write(text)
    def flush(self):
        pass

sys.stdout = Output()
sys.stderr = Output()

def terminal_input(prompt=""):
    if prompt:
        TerminalIO.write(prompt)
    return TerminalIO.readLine()

builtins.input = terminal_input

import maxdis_persesi

def run():
    maxdis_persesi.main()
