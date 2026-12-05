<?php
// EXPECT: 0
// A safe value assigned on the same path before the log call replaces the password, braces or not.
function f($logger, $password, $safe)
{
    $value = $password;
    if ($safe) {
        $value = 'redacted';
        $logger->info($value);
    }
    switch ($safe) {
        case 1:
            $value = 'redacted';
            $logger->info($value);
            break;
    }
}
