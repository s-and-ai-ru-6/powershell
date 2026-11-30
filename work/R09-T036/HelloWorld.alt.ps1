function Get-HelloWorld {
    <#
    .SYNOPSIS
    Outputs "Hello, World!"

    .DESCRIPTION
    Output "Hello, World!".

    .EXAMPLE
    Get-HelloWorld
    #>

    $greeting = 'Hello'
    $target = 'World'
    "{0}, {1}!" -f $greeting, $target
}
