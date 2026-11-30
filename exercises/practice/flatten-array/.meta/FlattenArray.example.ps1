Function Invoke-FlattenArray() {
    <#
    .SYNOPSIS
    Take a nested array and return a single flattened array with all values except null.

    .DESCRIPTION
    Given an array, flatten it and keep all values except null.

    .PARAMETER Array
    The nested array to be flattened.

    .EXAMPLE
    Invoke-FlattenArray -Array @(1, @(2, 3, $null, 4), @($null), 5)
    Return: @(1, 2, 3, 4, 5)
    #>
    [CmdletBinding()]
    Param(
        [System.Object[]]$Array
    )

    # Stream non-null scalar values left-to-right; nested arrays recurse and $null/empty inputs emit nothing.
    foreach ($element in $Array) {
        if ($element -is [Array]) {
            Invoke-FlattenArray -Array $element
        } elseif ($null -ne $element) {
            $element
        }
    }
}