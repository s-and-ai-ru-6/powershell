Function Invoke-Panagram() {
    <#
    .SYNOPSIS
    Determine if a sentence is a pangram.

    .DESCRIPTION
    A pangram is a sentence using every letter of the alphabet at least once.

    .PARAMETER Sentence
    The sentence to check

    .EXAMPLE
    Invoke-Panagram -Sentence "The quick brown fox jumps over the lazy dog"

    Returns: $true
    #>
    [CmdletBinding()]
    Param(
        [string]$Sentence
    )

    $lower = $Sentence.ToLowerInvariant()

    foreach ($code in 97..122) {
        if ($lower.IndexOf([char]$code) -lt 0) {
            return $false
        }
    }

    return $true
}
