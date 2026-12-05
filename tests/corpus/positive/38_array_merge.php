<?php
// EXPECT: 1
// array_merge keeps both arrays.
function login($logger, $token): void
{
    $context = array_merge(['event' => 'login'], ['value' => $token]);
    $logger->info('login', $context);
}
