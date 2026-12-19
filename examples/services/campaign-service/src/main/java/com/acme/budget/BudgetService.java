package com.acme.budget;

import java.math.BigDecimal;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BudgetService {
    private final BudgetRepository repository;

    public BudgetService(BudgetRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void capDailyBudget(long campaignId, BigDecimal cap) {
        var budget = repository.findByCampaignId(campaignId).orElseThrow();
        budget.setDailyCap(cap);
    }
}
