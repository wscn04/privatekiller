<?php
// EXPECT: 1
// Suppression without a reason must itself be reported (PK900).
function pay(string $cardNumber, $logger): void
{
    $logger->info($cardNumber); // privatekiller-ignore
}
