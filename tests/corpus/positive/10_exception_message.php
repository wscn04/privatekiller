<?php
// EXPECT: 1
// Sensitive data concatenated into an exception message.
function validate(string $iban): void
{
    throw new \InvalidArgumentException('Invalid IBAN: ' . $iban);
}
