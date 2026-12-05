<?php
// EXPECT: 0
// A context array filled with identifiers only.
function ship($logger, $orderId): void
{
    $context = [];
    $context['order'] = $orderId;
    $logger->info('shipped', $context);
}
