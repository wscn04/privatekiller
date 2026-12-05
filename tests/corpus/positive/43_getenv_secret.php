<?php
// EXPECT: 1
// The environment variable name says what it holds.
function boot($logger): void
{
    $logger->debug('db ' . getenv('DB_PASSWORD'));
}
