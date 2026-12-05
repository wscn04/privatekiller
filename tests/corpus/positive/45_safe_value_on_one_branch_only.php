<?php
// EXPECT: 1
// A safe value assigned on one branch does not clear the sensitive one on the other path.
function login($logger, $password, $debug)
{
    $message = $password;
    if ($debug) {
        $message = 'redacted';
    }
    $logger->info($message);
}
