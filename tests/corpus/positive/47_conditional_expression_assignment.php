<?php
// EXPECT: 3
// Second external review: an assignment inside `&&`, a ternary branch or `??=` runs on some paths only.
function shortCircuit($logger, $password, $safe)
{
    $value = $password;
    $safe && ($value = 'redacted');
    $logger->info($value);
}

function ternary($logger, $password, $safe)
{
    $value = $password;
    $safe ? ($value = 'redacted') : null;
    $logger->info($value);
}

function nullCoalescing($logger, $password)
{
    $value = $password;
    $value ??= 'redacted';
    $logger->info($value);
}
