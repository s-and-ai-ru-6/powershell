# Hints for Intergalactic Transmission

The transmitter reads the input bytes as one continuous bit sequence and
groups that sequence into seven data bits at a time. Each group is followed by
an even-parity bit in the rightmost position, making an eight-bit transmission.
A final partial group is right-padded with zero data bits before its parity bit
is added.

| Test case | Input sequence | Expected transmission | Why |
| --- | --- | --- | --- |
| `empty message` | `@()` | `@()` | There are no data bits to encode, so no transmission bytes are produced. |
| `0x00 is transmitted as 0x0000` | `@(0x00)` | `@(0x00, 0x00)` | The byte contains eight zero bits. The first seven form one all-zero data group; the remaining zero is padded to six data bits. Both groups have even parity, so each parity bit is zero. |

PowerShell displays these results as arrays of byte values: `@(0x00, 0x00)`
contains two transmitted bytes, not one wider integer. The hexadecimal
notation in the test names is a compact way to show those bytes. On receive,
each transmitted byte must have even parity; the existing tests expect a
`wrong parity` error when it does not. The table states only the behavior
covered by these valid byte-sequence examples. It does not define extra
coercion, ordering, or error rules for inputs outside the exercise contract.
