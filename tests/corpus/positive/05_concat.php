<?php
// EXPECT: 1
// Concatenation of a sensitive array element into the message.
function notify(array $payload, $logger): void
{
    $logger->error('Failed for token ' . $payload['access_token']);
}
