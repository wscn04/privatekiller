<?php
// EXPECT: 1
// Two-hop taint through concatenation.
function pay(string $cvv, $logger): void
{
    $part = 'cvv=' . $cvv;
    $msg = 'debug: ' . $part;
    $logger->debug($msg);
}
