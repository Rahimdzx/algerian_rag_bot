"""User and subscription models."""

from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import Column, Integer, String, DateTime, Boolean, Float, ForeignKey, Enum, Text
from sqlalchemy.orm import relationship, declarative_base

Base = declarative_base()


class PlanType(str, PyEnum):
    """Subscription plan types."""
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class User(Base):
    """User model."""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, nullable=True)
    full_name = Column(String, nullable=True)
    
    # Subscription
    plan = Column(Enum(PlanType), default=PlanType.FREE)
    subscription_expires = Column(DateTime, nullable=True)
    
    # Usage tracking
    queries_today = Column(Integer, default=0)
    last_query_date = Column(DateTime, default=datetime.utcnow)
    total_queries = Column(Integer, default=0)
    
    # Status
    is_active = Column(Boolean, default=True)
    is_banned = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    payments = relationship("Payment", back_populates="user")
    
    def can_query(self) -> bool:
        """Check if user can make a query."""
        if self.is_banned or not self.is_active:
            return False
        
        if self.plan == PlanType.FREE:
            # Reset daily counter
            if datetime.utcnow().date() > self.last_query_date.date():
                self.queries_today = 0
                self.last_query_date = datetime.utcnow()
            return self.queries_today < 5
        
        # Pro/Enterprise: check expiration
        if self.subscription_expires:
            return datetime.utcnow() < self.subscription_expires
        
        return False
    
    def increment_query(self):
        """Increment query counters."""
        self.queries_today += 1
        self.total_queries += 1
        self.last_query_date = datetime.utcnow()


class Payment(Base):
    """Payment record model."""
    __tablename__ = "payments"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Payment details
    amount = Column(Float, nullable=False)
    currency = Column(String, default="DZD")
    method = Column(String, nullable=False)  # CCP, BaridiMob, etc.
    
    # CCP/BaridiMob specific
    receipt_number = Column(String, nullable=True)
    receipt_image_path = Column(String, nullable=True)
    
    # Status
    status = Column(String, default="pending")  # pending, verified, rejected
    verified_by = Column(String, nullable=True)
    verified_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="payments")
    
    def verify(self, admin_username: str):
        """Mark payment as verified."""
        self.status = "verified"
        self.verified_by = admin_username
        self.verified_at = datetime.utcnow()
        
        # Activate user subscription
        if self.user and self.amount >= 1000:  # Pro plan
            self.user.plan = PlanType.PRO
            self.user.subscription_expires = datetime.utcnow().replace(
                day=datetime.utcnow().day + 30
            )