/* Output on the first serial port (COM1), which QEMU connects to the host. */
#ifndef SERIAL_H
#define SERIAL_H

void serial_init(void);
void serial_write(const char *text);

#endif
