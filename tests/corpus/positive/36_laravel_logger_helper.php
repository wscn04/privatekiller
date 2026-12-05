<?php
// EXPECT: 1
// Laravel's logger() helper returns the logger.
function login($password): void
{
    logger()->info('login', ['p' => $password]);
}
