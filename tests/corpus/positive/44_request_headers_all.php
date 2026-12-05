<?php
// EXPECT: 1
// All request headers, Authorization and Cookie included.
function trace($logger, $request): void
{
    $logger->info('headers', $request->headers->all());
}
