<?php
// EXPECT: 0
// Literal message mentioning the word "password" is not a leak.
function reset($logger): void
{
    $logger->info('password reset email sent');
}
