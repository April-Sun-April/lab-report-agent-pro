# OS_exp6 - filetools

This folder contains a minimal implementation of the `filetools` program for Experiment 6 (Linux file system calls).

Build (on WSL/Ubuntu):

```bash
gcc -Wall -Wextra -o filetools filetools.c
```

Run:

```bash
./filetools
```

Menu:
- 0: Exit
- 1: Create new file
- 2: Write file (enter text, end with a line containing only `EOF`)
- 3: Read file (prints contents)
- 4: Modify file permissions (`chmod`)
- 5: View file permissions (`stat`)

Notes:
- Use octal mode like `0644` when entering permissions.
- This program is intended to run on Linux / WSL; Windows native paths may behave differently.
