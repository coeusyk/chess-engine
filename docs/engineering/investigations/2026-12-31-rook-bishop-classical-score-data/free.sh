#!/bin/bash
# free.sh COMMAND... : runs a command for a free host, without the two shared slots of run.sh. Fixed node counts only, never for a time measurement.
exec nice -n 5 "$@"
