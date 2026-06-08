# UI Overhaul Plan — Match Vercel Chatbot Aesthetic

## Phase 1: CSS Variables & Animations (globals.css)
- Add oklch dark mode color system
- Add shadow variables (card, float, composer)
- Add animations: fade-up, message-in, shimmer, thinking-dot, glow-pulse
- Add spring/bounce/smooth easing curves
- Update font settings (ss01, ss02, cv01)

## Phase 2: Shimmer Component (new file)
- CSS-only shimmer effect (no framer-motion needed)
- Animated gradient text for "Thinking..."

## Phase 3: Message Component Overhaul (ChatMessage.tsx)
- Remove chat bubbles, use flat layout
- Assistant: sparkles icon (left) + content (right)
- User: subtle gradient bg, rounded-2xl, right-aligned
- Text: 13px/1.65

## Phase 4: Thinking Component (new file)
- Shimmer "Thinking..." during streaming
- Collapsible "Thought for X seconds" after

## Phase 5: Tool Component (ChatMessage.tsx)
- Replace <details> with styled collapsible
- Wrench icon + tool name + status badge
- ChevronDown for expand/collapse

## Phase 6: Greeting Component (new file)
- Animated "What can I help with?"
- Subtitle with fade-up animation

## Phase 7: Input Component (ChatContainer.tsx)
- Textarea instead of input
- State-aware submit icon
- Shadow effects
