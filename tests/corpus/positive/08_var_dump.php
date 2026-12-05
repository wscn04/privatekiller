<?php
// EXPECT: 1
// PHP builtin dump of a whole request object.
function handle(Request $request): void
{
    var_dump($request);
}
