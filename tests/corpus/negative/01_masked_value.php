<?php
// EXPECT: 0
// Logging a non-sensitive derived value.
function pay(string $orderId, $logger): void
{
    $logger->info('paid', ['order' => $orderId, 'status' => 'ok']);
}
