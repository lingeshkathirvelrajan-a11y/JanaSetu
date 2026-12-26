import { expect, test } from '@playwright/test';
import { expectNoHorizontalOverflow, signInAsDemoRole } from './fixtures/test-helpers';

test.describe('JanaSetu AI — Smart Civic Assistant', () => {
  test('unauthenticated visitor sees sign-in prompt and does not call protected chat API', async ({ page }) => {
    let chatApiCalled = false;
    await page.route('**/api/v1/ai/assistant/chat', async (route) => {
      chatApiCalled = true;
      await route.continue();
    });

    await page.goto('/');
    await page.getByRole('button', { name: 'Open JanaSetu AI Smart Civic Assistant' }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog.getByText('Sign in to chat with JanaSetu AI')).toBeVisible();
    await expect(dialog.getByRole('link', { name: 'Sign in' })).toBeVisible();
    expect(chatApiCalled).toBe(false);
  });

  test('authenticated citizen chats in English & Tamil, recovers from network error, clears chat, and clears on sign-out', async ({ page }) => {
    await signInAsDemoRole(page, 'citizen');
    await expect(page).toHaveURL(/\/citizen$/);

    // Contextual dashboard button opens single widget instance
    await page.getByRole('button', { name: 'Ask JanaSetu AI' }).first().click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog.getByText('Smart Civic Assistant')).toBeVisible();

    // 1. Click suggested question (offline fallback mode in E2E server)
    await dialog.getByRole('button', { name: 'How do I report a pothole?' }).click();
    await expect(dialog.getByText('Verified KB Fallback').first()).toBeVisible();
    await expect(dialog.getByText('/citizen/report').first()).toBeVisible();

    // 2. Follow-up question preserves conversation
    const composer = dialog.getByPlaceholder('Ask a question about JanaSetu...');
    await composer.fill('What photo should I upload?');
    await composer.press('Enter');
    await expect(dialog.getByText('5 MB').first()).toBeVisible();

    // 3. Language switch EN -> தமிழ் inside widget updates labels without losing prior messages
    await dialog.getByRole('button', { name: 'தமிழ்', exact: true }).click();
    await expect(dialog.getByText('ஸ்மார்ட் குடிமக்கள் உதவியாளர்')).toBeVisible();
    await expect(dialog.getByText('How do I report a pothole?')).toBeVisible();

    // Ask a Tamil follow-up question
    const taComposer = dialog.getByPlaceholder('ஜனசேது பற்றி ஒரு கேள்வி கேளுங்கள்...');
    await taComposer.fill('ஆட்சேபனை எழுப்புவது எப்படி?');
    await taComposer.press('Enter');
    await expect(dialog.getByText('disputed').first()).toBeVisible();

    // Verify no horizontal overflow on mobile 360px with widget open in Tamil
    await page.setViewportSize({ width: 360, height: 740 });
    await expectNoHorizontalOverflow(page, 'CivicAssistantWidget open in Tamil @ 360px');
    await page.setViewportSize({ width: 1280, height: 720 });

    // 4. Simulate transient API failure -> previous messages stay intact & Retry recovers cleanly
    let failOnce = true;
    await page.route('**/api/v1/ai/assistant/chat', async (route) => {
      if (failOnce) {
        failOnce = false;
        await route.abort('failed');
        return;
      }
      await route.continue();
    });
    await taComposer.fill('எனது புகார் நிலையை எவ்வாறு கண்காணிப்பது?');
    await taComposer.press('Enter');
    await expect(dialog.getByRole('alert')).toBeVisible();
    // Prior messages still visible
    await expect(dialog.getByText('How do I report a pothole?')).toBeVisible();
    await expect(dialog.getByText('ஆட்சேபனை எழுப்புவது எப்படி?')).toBeVisible();

    // Click Retry -> succeeds and renders tracking guidance
    await dialog.getByRole('button', { name: 'மீண்டும் முயற்சி செய்' }).click();
    await expect(dialog.getByText('எனது புகார் நிலையை எவ்வாறு கண்காணிப்பது?')).toBeVisible();

    // 5. Switch back to English and Clear chat
    await dialog.getByRole('button', { name: 'EN', exact: true }).click();
    await dialog.getByRole('button', { name: 'Clear chat' }).click();
    await expect(dialog.getByText('How do I report a pothole?')).toHaveCount(1); // Suggested button returns

    // Send one message before sign-out to verify history clears on sign-out
    await dialog.getByRole('button', { name: 'How do I report a pothole?' }).click();
    await expect(dialog.getByText('Verified KB Fallback').first()).toBeVisible();
    await dialog.getByRole('button', { name: 'Close JanaSetu AI assistant' }).click();

    await page.getByRole('button', { name: 'Sign out' }).click();
    await expect(page).toHaveURL(/\/$/);

    // Re-open widget while signed out -> shows sign-in gate, no stale messages
    await page.getByRole('button', { name: 'Open JanaSetu AI Smart Civic Assistant' }).click();
    await expect(page.getByRole('dialog').getByText('Sign in to chat with JanaSetu AI')).toBeVisible();
  });

  test('renders malicious HTML/script payloads as inert text without XSS execution', async ({ page }) => {
    await signInAsDemoRole(page, 'citizen');
    await expect(page).toHaveURL(/\/citizen$/);

    await page.route('**/api/v1/ai/assistant/chat', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          reply: 'Advisory <script>window.__xss=1</script> and <img src=x onerror="window.__xss=2">',
          language: 'en',
          is_advisory: true,
          source_mode: 'llm',
          fallback_reason: null,
          sources: [{ id: 'register_issue', title: 'How to Report a Civic Issue' }],
          model: 'gemini-3.5-flash-lite',
          disclaimer: 'Advisory guidance only.',
        }),
      });
    });

    await page.getByRole('button', { name: 'Ask JanaSetu AI' }).first().click();
    const dialog = page.getByRole('dialog');
    await dialog.getByRole('button', { name: 'How do I report a pothole?' }).click();
    await expect(dialog.getByText('AI Generated')).toBeVisible();
    await expect(dialog.getByText('<script>window.__xss=1</script>')).toBeVisible();

    const xssFlag = await page.evaluate(() => (window as unknown as { __xss?: number }).__xss);
    expect(xssFlag).toBeUndefined();
  });
});
