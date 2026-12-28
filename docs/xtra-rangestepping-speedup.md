# Potential Speedup for Range Stepping

While the current implementation of range stepping does already cover a lot of ground, there is still the problem that when one "steps over" a line, one will necessarily stop for each procedure call. The reason is that we leave the range. GDB will then set a BP at the return address inside the range, continue execution, and after returning back into the range, another range-stepping action is called.

It would be much faster not to stop after the call, of course. And this is what a "step over" command is meant to do.  However, there is only one rangestepping command that does not distinguish between stepping over and stepping into.

What we see in the stream of GDB commands is the following:

``` 
$vCont;r<START>,<END>:1  ;; range stepping required
T05 ... PC out of range  ;; stopped in a function
$m 80...                 ;; looking into prog
$m 00...                 ;; looking into stack
$m 00...                 ;; looking somewhere else
$Z1,<addr>,2             ;; set breakpoint inside range (return address)
$vCont;c                 ;; finish function and stop after return
T05 ... PC at <addr>     ;; break after return
$m 00...
$z1,<addr>               ;; remove temp breakpoint
$vCont;r<START>,<END>:1  ;; continue with range stepping
```

At the point where `$vCont;c` is requested, the range stepping scaffold is deleted, and the temporary hardware BPs are deallocated. When the second `$vCont;r<START>,<END>:1` command is received, the range stepping scaffold is set up again, and range stepping is continued.

In case of a "step into" command, the sequence looks different.

```
$vCont;r<START>,<END>:1  ;; range stepping required
T05 ... PC out of range  ;; stopped in a function
$m 80...                 ;; looking into prog
$m 00...                 ;; looking into stack
$m 00...                 ;; looking somewhere else
$Z1,<func>,2             ;; set breakpoint outside range (start of function address)
$vCont;c                 ;; continue
T05 ... PC at <func>     ;; stop inside function
$z1,<func>,2             ;; remove temp BP
$m 00 ...
```

This means that if the first kind of sequence is observed, GDB has stepped over the call that returns to `<addr>`. Ignoring `m` (and perhaps `x`) records, the sequence is:

1. `$vCont;r<range>`
2. `$Z1,<addr>` with `<addr>` inside `<range>`
3. `$vCont;c`
4. `$z1,<addr>` with the same `<addr>`
5. `$vCont;r<range>` with the same range

From then on, range stepping in this range can ignore the direct call (`call` or `rcall`) that returns to `<addr>`, as a branch point and as an exit. The return addresses collected this way are kept as long as GDB keeps range stepping in the same range, so that a second call in the same line is added when GDB steps over it as well. Any other record, or a different range, clears them.

Why only that call, and not all calls in the range? The sequence does not tell `next` from `step`: `step` steps over a function without line info in the same way, for instance a libgcc helper such as `__mulsi3`. In a line like `r = nodebug(a) + bar(a);`, GDB sends exactly the same records for `step` and for `next` until the call of `bar`. If all calls were ignored from then on, `step` would run through `bar` instead of stopping in it. Whether GDB steps into a function depends only on that function, though, and the target of a direct call is fixed. So GDB would step over a call it has stepped over once again, whether it executes `next` or `step`. Indirect calls (`icall`, `eicall`) are never ignored, because their target may differ from one call to the next.

The collected return addresses must not survive into the next command, since a call that `next` stepped over may be one that `step` enters. When execution stops and the stop is reported to the user, GDB queries the thread list (`$qfThreadInfo`, or `$qL` with a stub that does not support it), which clears them. GDB does so from version 7.9 on, in `normal_stop()`, through which every stop reported to the user goes. Versions 7.7 and 7.8 already use range stepping, but do not query the thread list at stops (the avr-gdb of Arduino's avr-gcc 7.3.0-atmel3.6.1 toolchain is such a version, a snapshot from July 2014). For this reason, the collected return addresses are only used once GDB has queried the thread list after an execution request; the queries of the initialization sequence do not count, and a new connection has to show it again. With an older GDB, range stepping works, but every call leaves the range.

The first version of this method, from version 1.2.1 on, ignored all calls in the range once the sequence had been observed. The restriction to the call sites GDB has stepped over came after version 2.4.0.
