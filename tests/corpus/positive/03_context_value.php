<?php
// EXPECT: 1
// Context array with an innocent key but a sensitive value.
function refund($logger, string $cvv): void
{
    $logger->info('refund started', ['code' => $cvv]);
}
