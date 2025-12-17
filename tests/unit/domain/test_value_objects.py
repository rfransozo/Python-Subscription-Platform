from decimal import Decimal

import pytest

from src.domain.shared.value_objects import Money


class TestMoney:
    """Tests for Money value object."""

    def test_create_money(self) -> None:
        """Test creating a Money instance."""
        money = Money(amount=Decimal("10.00"), currency="USD")
        assert money.amount == Decimal("10.00")
        assert money.currency == "USD"

    def test_negative_amount_raises_error(self) -> None:
        """Test that negative amount raises error."""
        with pytest.raises(ValueError, match="negative"):
            Money(amount=Decimal("-10.00"), currency="USD")

    def test_invalid_currency_raises_error(self) -> None:
        """Test that invalid currency code raises error."""
        with pytest.raises(ValueError, match="3-letter"):
            Money(amount=Decimal("10.00"), currency="US")

    def test_money_zero(self) -> None:
        """Test creating zero money."""
        zero = Money.zero("EUR")
        assert zero.amount == Decimal("0")
        assert zero.currency == "EUR"

    def test_money_from_cents(self) -> None:
        """Test creating money from cents."""
        money = Money.from_cents(999, "USD")
        assert money.amount == Decimal("9.99")
        assert money.cents == 999

    def test_money_addition(self) -> None:
        """Test adding two Money instances."""
        m1 = Money(amount=Decimal("10.00"), currency="USD")
        m2 = Money(amount=Decimal("5.50"), currency="USD")
        result = m1.add(m2)

        assert result.amount == Decimal("15.50")
        assert result.currency == "USD"

    def test_money_addition_different_currency_raises_error(self) -> None:
        """Test that adding different currencies raises error."""
        m1 = Money(amount=Decimal("10.00"), currency="USD")
        m2 = Money(amount=Decimal("5.00"), currency="EUR")

        with pytest.raises(ValueError, match="different currencies"):
            m1.add(m2)

    def test_money_subtraction(self) -> None:
        """Test subtracting two Money instances."""
        m1 = Money(amount=Decimal("10.00"), currency="USD")
        m2 = Money(amount=Decimal("3.50"), currency="USD")
        result = m1.subtract(m2)

        assert result.amount == Decimal("6.50")

    def test_money_subtraction_negative_result_raises_error(self) -> None:
        """Test that subtraction resulting in negative raises error."""
        m1 = Money(amount=Decimal("5.00"), currency="USD")
        m2 = Money(amount=Decimal("10.00"), currency="USD")

        with pytest.raises(ValueError, match="negative"):
            m1.subtract(m2)

    def test_money_multiplication(self) -> None:
        """Test multiplying Money by a factor."""
        money = Money(amount=Decimal("10.00"), currency="USD")
        result = money.multiply(Decimal("2.5"))

        assert result.amount == Decimal("25.00")

    def test_money_string_representation(self) -> None:
        """Test Money string representation."""
        money = Money(amount=Decimal("10.99"), currency="USD")
        assert str(money) == "USD 10.99"

    def test_money_equality(self) -> None:
        """Test Money equality."""
        m1 = Money(amount=Decimal("10.00"), currency="USD")
        m2 = Money(amount=Decimal("10.00"), currency="USD")
        m3 = Money(amount=Decimal("10.00"), currency="EUR")

        assert m1 == m2
        assert m1 != m3

    def test_money_is_immutable(self) -> None:
        """Test that Money is immutable (frozen dataclass)."""
        money = Money(amount=Decimal("10.00"), currency="USD")

        with pytest.raises(Exception):  # FrozenInstanceError
            money.amount = Decimal("20.00")  # type: ignore

