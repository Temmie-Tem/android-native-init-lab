/* Day-candidate payload for the existing authenticated service exchange. */
#include <stdint.h>
#include <string.h>

enum { DAY_WEB_SIZE = 88, DAY_LINE_SIZE = 128, DAY_DATA_SIZE = DAY_WEB_SIZE + DAY_LINE_SIZE };

static int day_service_payload(uint8_t data[DAY_DATA_SIZE],
                               const uint8_t web[DAY_WEB_SIZE],
                               const char *power_line, size_t length)
{
    if (length < 2 || length > DAY_LINE_SIZE || power_line[length - 1] != '\n' ||
        memchr(power_line, '\0', length) || memchr(power_line, '\n', length - 1))
        return -1;
    memcpy(data, web, DAY_WEB_SIZE);
    memset(data + DAY_WEB_SIZE, 0, DAY_LINE_SIZE);
    memcpy(data + DAY_WEB_SIZE, power_line, length);
    return 0;
}
