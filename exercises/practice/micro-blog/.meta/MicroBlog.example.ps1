Function Invoke-MicroBlog() {
    <#
    .SYNOPSIS
    Implement a function to make micro blog post that only of 5 or less characters.

    .DESCRIPTION
    Given a string, truncate it into a string of maximum 5 characters.

    .PARAMETER Post
    A string object contains Unicode text encoding: alphabets, symbols or even emojis.

    .EXAMPLE
    Invoke-MicroBlog -Post "Lightning"
    Returns: "Light"
    #>
    [CmdletBinding()]
    Param(
        [string]$Post
    )
    $maxTextElements = 5
    # Invariant: ParseCombiningCharacters returns the UTF-16 start indices of Unicode text elements
    # (grapheme clusters), so slicing up to $textElementStarts[$maxTextElements] keeps surrogate pairs
    # and combining sequences intact instead of splitting mid-character.
    $textElementStarts = [System.Globalization.StringInfo]::ParseCombiningCharacters($Post)
    if ($textElementStarts.Length -le $maxTextElements) {
        return $Post
    }

    return $Post.Substring(0, $textElementStarts[$maxTextElements])
}