<?php
// EXPECT: 1
// String interpolation of a sensitive property into the message.
class Checkout
{
    public function run($logger): void
    {
        $logger->warning("Card {$this->cardNumber} declined");
    }
}
