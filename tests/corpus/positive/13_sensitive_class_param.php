<?php
// EXPECT: 1
// Typed parameter of a sensitive class logged as a whole.
function audit(PaymentRequest $req, $logger): void
{
    $logger->info('incoming', ['request' => $req]);
}
