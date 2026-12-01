#adapt from https://exercism.org/tracks/python/exercises/pig-latin/solutions/chuckwondo
Function Invoke-PigLatin() {
    <#
    .SYNOPSIS
    Implement a program that translates from English to Pig Latin.

    .DESCRIPTION
    Pig Latin is a made-up children's language that's intended to be confusing.
    It obeys a few simple rules (below), but when it's spoken quickly it's really difficult for non-children (and non-native speakers) to understand.

    - **Rule 1**: If a word begins with a vowel sound, add an "ay" sound to the end of the word.
    Please note that "xr" and "yt" at the beginning of a word make vowel sounds (e.g. "xray" -> "xrayay", "yttria" -> "yttriaay").
    - **Rule 2**: If a word begins with a consonant sound, move it to the end of the word and then add an "ay" sound to the end of the word.
    Consonant sounds can be made up of multiple consonants, such as the "ch" in "chair" or "st" in "stand" (e.g. "chair" -> "airchay").
    - **Rule 3**: If a word starts with a consonant sound followed by "qu", move it to the end of the word, and then add an "ay" sound to the end of the word (e.g. "square" -> "aresquay").
    - **Rule 4**: If a word contains a "y" after a consonant cluster or as the second letter in a two letter word it makes a vowel sound (e.g. "rhythm" -> "ythmrhay", "my" -> "ymay").

    There are a few more rules for edge cases, and there are regional variants too.
    Check the tests for all the details.

    .PARAMETER Text
    A string represent a word or phrase in English.

    .EXAMPLE
    Invoke-PigLatin -Text "exercism"
    Returns: "exercismay"
    #>
    [CmdletBinding()]
    Param(
        [string]$Text
    )
    # Complexity & invariant:
    # - Input size is W space-separated words (total length N characters).
    # - Splitting ($Text -split " ") and joining ($translated -join " ") each take O(N) time and O(N) space.
    # - For each word, the anchored regex `^(x(?!r)|y(?!t)|[^aeiouqxy]*(?:qu?)?)(.+)$` matches a single
    #   leading consonant/cluster prefix in linear time relative to that word's length (no catastrophic backtracking
    #   on valid alphabetic words because the prefix class excludes vowels and ends before `(.+)`).
    # - Total time and auxiliary space are O(N) (or O(W * L_avg)), plus constant PowerShell pipeline overhead per word.
    $pattern = "^(x(?!r)|y(?!t)|[^aeiouqxy]*(?:qu?)?)(.+)$"
    
    $translated = $Text -split " " | ForEach-Object {
        $_ -match $pattern | Out-Null
        "$($Matches[2])$($Matches[1])ay"
    }
    $translated -join " "
}