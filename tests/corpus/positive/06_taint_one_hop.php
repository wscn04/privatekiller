<?php
// EXPECT: 1
// One-hop taint: sensitive value copied to an innocent variable first.
function pay(string $cardNumber, $logger): void
{
    $value = $cardNumber;
    $logger->info($value);
}
