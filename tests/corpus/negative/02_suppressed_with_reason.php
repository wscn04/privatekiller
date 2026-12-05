<?php
// EXPECT: 0
// Valid suppression with a reason.
function pay(string $cardNumber, $logger): void
{
    // privatekiller-ignore: value is already masked upstream by CardMasker
    $logger->info($cardNumber);
}
