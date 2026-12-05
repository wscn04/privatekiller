<?php
// EXPECT: 1
// Context array with a sensitive key name.
function login(string $user, string $pass, $logger): void
{
    $logger->debug('login attempt', ['user' => $user, 'password' => $pass]);
}
