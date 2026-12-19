package com.acme.billing;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InvoiceService {

    @Transactional
    public void markPaid(long invoiceId) {
        // ...
    }
}
