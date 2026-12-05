<?php
// EXPECT: 1
// compact() builds an array from variable names; the name is the key.
function login($logger, $password): void
{
    $logger->info('login', compact('password'));
}
