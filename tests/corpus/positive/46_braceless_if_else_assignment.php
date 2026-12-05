<?php
// EXPECT: 1
// Second external review: without braces the safe assignment is the if body only; the log call
// on the else path still receives the password.
function f($logger, $password, $safe)
{
    $value = $password;
    if ($safe)
        $value = 'redacted';
    else
        $logger->info($value);
}
