# Build check

One block: copy it with the button at its top right.

The current check, for its own chat. After its reply, the next one replaces it.

## Arm compiler

```
BUILD CHECK 1 - ARM COMPILER
New chat: everything is in this message. Read only. Run nothing. No names in the reply.
The analyzer reads C++ code with libclang. To read it as the Arm build does, it asks the Arm
Compiler (armclang) on this machine for its header folders and macros (setting armCompiler.path).
Inputs: the output of "python analyzer.py doctor", saved as a file <path>; the V6 run log
<path>; one compile_commands.json <path>.
1. doctor file, the line "arm compiler": which case?
   not set | runs (N header folders, M macros) | install read (could not run) |
   ARMCC missing (could not run, fix names __ARMCC_VERSION) | path wrong
2. V6 log: any line starting "armCompiler ["? Any line "The build runs ... set armCompiler.path"?
3. compile_commands.json: which compiler do its entries name: armclang, armcc or other?
Reply with only this line, filling each _ :
D: arm _ folders _ macros _ | armCompiler line _ | set-path line _ | build _
```
