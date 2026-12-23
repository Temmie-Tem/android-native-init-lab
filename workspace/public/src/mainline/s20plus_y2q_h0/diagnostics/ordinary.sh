test "$(id -u)" = 1000 || exit 11
for group in memory watchdog pmic thermal cpu display pcie ufs
do
    cat "/proc/y2q/$group" || echo "failed $group"
done
