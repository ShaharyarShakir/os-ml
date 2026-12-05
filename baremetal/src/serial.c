/*
 * Polled output on a 16550-compatible UART (serial chip) at the standard PC
 * address 0x3F8. Adapted from the owner's tiny-kernel project.
 */
#include "serial.h"

#include "port.h"

#define COM1 0x3F8
#define LINE_STATUS (COM1 + 5)
#define TX_EMPTY 0x20 /* the chip can take another byte */

void serial_init(void)
{
    outb(COM1 + 1, 0x00); /* no interrupts: we poll */
    outb(COM1 + 3, 0x80); /* expose the baud rate divisor */
    outb(COM1 + 0, 0x01); /* divisor 1: 115200 baud */
    outb(COM1 + 1, 0x00);
    outb(COM1 + 3, 0x03); /* 8 data bits, no parity, 1 stop bit */
    outb(COM1 + 2, 0xC7); /* enable and clear the buffers */
}

static void put(char c)
{
    while ((inb(LINE_STATUS) & TX_EMPTY) == 0) {
    }
    outb(COM1, (uint8_t)c);
}

void serial_write(const char *text)
{
    for (; *text != '\0'; text++)
        put(*text);
}
