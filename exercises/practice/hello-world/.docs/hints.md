# Hints

## General

- `HelloWorld.tests.ps1` dot-sources `HelloWorld.ps1` and checks `Get-HelloWorld | Should -Be 'Hello, World!'`.
- In the starter file, `Get-HelloWorld` is intentionally unsolved and returns `'Goodbye, Mars!'`.

## Approach Selection

You can produce the expected greeting in PowerShell using two distinct representations and control flows:

### 1. Direct String Literal (`return` with a single constant string)

- **Representation**: A single pre-assembled string literal (`"Hello, World!"` or `'Hello, World!'`).
- **Control flow**: Explicit `return` of that literal value.
- **Cost & trade-off**: Because the entire string is known at parse time, PowerShell returns a single constant `System.String` with no runtime formatting or extra array allocations. Prefer this when the output text is completely fixed.

### 2. Composite Format Template (structured parts + `-f` pipeline output)

- **Representation**: Separate data parts (a greeting token and a target token) combined through a format template (`"{0}, {1}!" -f $greeting, $target`).
- **Control flow**: Evaluating the expression directly onto PowerShell's output stream (implicit pipeline output rather than `return`).
- **Extra work & trade-off**: Calling `-f` invokes .NET `String.Format`, which parses the template string, boxes/packs the two arguments into an `object[]`, and allocates a new `System.String` on every call. This extra work is unnecessary for a fixed greeting, but becomes clearer and easier to maintain when the greeting or target is parameterized or localized.

### Worked Example

Consider composing a greeting for `'Hi'` and `'PowerShell'` using the template approach:

```powershell
$greeting = 'Hi'
$target   = 'PowerShell'
"{0}, {1}!" -f $greeting, $target
# Evaluates to: 'Hi, PowerShell!'
```

For `hello-world`, replacing `'Hi'` and `'PowerShell'` with the canonical greeting tokens (or returning the fixed string directly) produces the exact `System.String` expected by `HelloWorldTest`.
