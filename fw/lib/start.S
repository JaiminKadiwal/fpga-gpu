# start.S: runs first, at address 0. Sets up the stack and the variables, then calls main.
    .section .start, "ax"
    .globl _start
_start:
    .option push
    .option norelax
    la   gp, __global_pointer$
    .option pop
    la   sp, _stack_top

    la   t0, _data_load             # variables with a starting value: copied, so that a reset starts from them again
    la   t1, _data_start
    la   t2, _data_end
1:  bgeu t1, t2, 2f
    lw   t3, 0(t0)
    sw   t3, 0(t1)
    addi t0, t0, 4
    addi t1, t1, 4
    j    1b

2:  la   t1, _bss_start             # the others start at 0
    la   t2, _bss_end
3:  bgeu t1, t2, 4f
    sw   zero, 0(t1)
    addi t1, t1, 4
    j    3b

4:  call main
    ebreak                          # main is not meant to return: stop the core
