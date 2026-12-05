<?php
// EXPECT: 1
// Direct: dictionary-named variable passed straight into a PSR-3 logger.
class PaymentService
{
    public function charge(string $cardNumber, float $amount): void
    {
        $this->logger->info($cardNumber);
    }
}
