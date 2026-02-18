# Angular Helpdesk — Full Front-End Architecture Plan

> **Source:** Python CLI Helpdesk (Clean Architecture)
> **Target:** Angular 17+ standalone SPA — all business logic in TypeScript, no backend
> **Date:** 2026-02-17

---

## Table of Contents

1. [Existing Codebase Summary](#1-existing-codebase-summary)
2. [Folder Structure](#2-folder-structure)
3. [Data Models](#3-data-models)
4. [Domain Rules Layer](#4-domain-rules-layer)
5. [Persistence Abstraction](#5-persistence-abstraction)
6. [Repositories](#6-repositories)
7. [Services (Business Logic)](#7-services-business-logic)
8. [State Management](#8-state-management)
9. [Routing](#9-routing)
10. [UI Pages & Flows](#10-ui-pages--flows)
11. [Validation & Error Handling](#11-validation--error-handling)
12. [Seed Data](#12-seed-data)
13. [Configuration](#13-configuration)
14. [Python → Angular Mapping](#14-python--angular-mapping)
15. [Architectural Constraints](#15-architectural-constraints)

---

## 1. Existing Codebase Summary

### Domain Entities

| Entity    | Fields                                                                                     |
| --------- | ------------------------------------------------------------------------------------------ |
| `User`    | `id`, `username`, `role` (ADMIN / AGENT / REQUESTER)                                       |
| `Ticket`  | `id`, `title`, `description`, `status`, `requester_id`, `assignee_id`, `created_at`, `updated_at` |
| `Comment` | `id`, `ticket_id`, `author_id`, `content`, `created_at`                                    |

**Status enum:** `OPEN`, `IN_PROGRESS`, `WAITING_CUSTOMER`, `RESOLVED`, `CLOSED`.

### Business Rules

#### Permissions

| Action          | REQUESTER  | AGENT          | ADMIN |
| --------------- | ---------- | -------------- | ----- |
| Create ticket   | ✅ Yes      | ❌ No           | ❌ No  |
| View tickets    | Own only   | Assigned only  | All   |
| Change status   | ❌ No       | Assigned only  | Any   |
| Assign ticket   | ❌ No       | ❌ No           | ✅ Yes |
| Add comment     | Own tickets| Assigned tickets| Any  |
| Export report   | ❌ No       | ❌ No           | ✅ Yes |

#### Status Transitions

```
OPEN → IN_PROGRESS
IN_PROGRESS → WAITING_CUSTOMER | RESOLVED
WAITING_CUSTOMER → IN_PROGRESS
RESOLVED → CLOSED
CLOSED → (none)
```

#### SLA

- A ticket is **OVERDUE** when `status == OPEN` and `created_at` is older than **48 hours**.
- Overdue is computed **dynamically** (never stored in DB/storage).

#### Auth

- PBKDF2 password hashing with salt+hash storage format.
- Login validates username + password.
- 3 demo users seeded on first run.

---

## 2. Folder Structure

```
helpdesk-app/
├── angular.json
├── package.json
├── tsconfig.json
├── src/
│   ├── index.html
│   ├── main.ts
│   ├── styles.scss
│   ├── app/
│   │   ├── app.component.ts
│   │   ├── app.routes.ts
│   │   ├── app.config.ts
│   │   │
│   │   ├── domain/                          ← pure TypeScript, zero Angular imports
│   │   │   ├── enums/
│   │   │   │   ├── role.enum.ts
│   │   │   │   └── ticket-status.enum.ts
│   │   │   ├── models/
│   │   │   │   ├── user.model.ts
│   │   │   │   ├── ticket.model.ts
│   │   │   │   └── comment.model.ts
│   │   │   ├── rules/
│   │   │   │   ├── status-transitions.ts    ← ALLOWED_TRANSITIONS map
│   │   │   │   ├── permissions.ts           ← canView, canCreate, canAssign …
│   │   │   │   └── sla.ts                   ← isOverdue(ticket, slaHours)
│   │   │   └── errors.ts                    ← PermissionError, NotFoundError …
│   │   │
│   │   ├── persistence/                     ← storage abstraction layer
│   │   │   ├── storage.interface.ts         ← IStorageAdapter<T> interface
│   │   │   ├── local-storage.adapter.ts     ← localStorage implementation
│   │   │   ├── id-generator.ts              ← auto-increment helper
│   │   │   └── seed-data.ts                 ← demo users / initial data
│   │   │
│   │   ├── repositories/                    ← data-access layer (uses persistence)
│   │   │   ├── user.repository.ts
│   │   │   ├── ticket.repository.ts
│   │   │   └── comment.repository.ts
│   │   │
│   │   ├── services/                        ← business logic (mirrors Python services)
│   │   │   ├── auth.service.ts
│   │   │   ├── ticket.service.ts
│   │   │   └── report.service.ts
│   │   │
│   │   ├── state/                           ← lightweight reactive state
│   │   │   └── auth.state.ts                ← BehaviorSubject<User | null>
│   │   │
│   │   ├── guards/
│   │   │   ├── auth.guard.ts                ← redirects to /login if unauthenticated
│   │   │   └── role.guard.ts                ← restricts routes by Role
│   │   │
│   │   ├── shared/
│   │   │   ├── components/
│   │   │   │   ├── navbar/
│   │   │   │   └── status-badge/
│   │   │   ├── pipes/
│   │   │   │   ├── overdue.pipe.ts
│   │   │   │   └── relative-time.pipe.ts
│   │   │   └── validators/
│   │   │       └── form-validators.ts       ← requireNonEmpty, etc.
│   │   │
│   │   └── pages/                           ← routed components (presentation only)
│   │       ├── login/
│   │       │   └── login.component.ts
│   │       ├── ticket-list/
│   │       │   └── ticket-list.component.ts
│   │       ├── ticket-detail/
│   │       │   └── ticket-detail.component.ts
│   │       ├── ticket-create/
│   │       │   └── ticket-create.component.ts
│   │       └── reports/
│   │           └── reports.component.ts
│   │
│   └── environments/
│       └── environment.ts                   ← slaOverdueHours: 48
```

---

## 3. Data Models

### Enums

```ts
// domain/enums/role.enum.ts
export enum Role {
  ADMIN       = 'ADMIN',
  AGENT       = 'AGENT',
  REQUESTER   = 'REQUESTER',
}
```

```ts
// domain/enums/ticket-status.enum.ts
export enum TicketStatus {
  OPEN              = 'OPEN',
  IN_PROGRESS       = 'IN_PROGRESS',
  WAITING_CUSTOMER  = 'WAITING_CUSTOMER',
  RESOLVED          = 'RESOLVED',
  CLOSED            = 'CLOSED',
}
```

### Interfaces

```ts
// domain/models/user.model.ts
import { Role } from '../enums/role.enum';

export interface User {
  id: number;
  username: string;
  passwordHash: string;   // kept in storage only, never exposed to components
  role: Role;
}

// Public projection (no password hash)
export type UserView = Omit<User, 'passwordHash'>;
```

```ts
// domain/models/ticket.model.ts
import { TicketStatus } from '../enums/ticket-status.enum';

export interface Ticket {
  id: number;
  title: string;
  description: string;
  status: TicketStatus;
  requesterId: number;
  assigneeId: number | null;
  createdAt: string;   // ISO-8601
  updatedAt: string;   // ISO-8601
}

export interface TicketView {
  ticket: Ticket;
  overdue: boolean;
}
```

```ts
// domain/models/comment.model.ts
export interface Comment {
  id: number;
  ticketId: number;
  authorId: number;
  content: string;
  createdAt: string;   // ISO-8601
}
```

---

## 4. Domain Rules Layer

> **Constraint:** pure TypeScript — zero Angular imports. Framework-agnostic.

### Status Transitions

```ts
// domain/rules/status-transitions.ts
import { TicketStatus } from '../enums/ticket-status.enum';

export const ALLOWED_TRANSITIONS: Record<TicketStatus, TicketStatus[]> = {
  [TicketStatus.OPEN]:              [TicketStatus.IN_PROGRESS],
  [TicketStatus.IN_PROGRESS]:       [TicketStatus.WAITING_CUSTOMER, TicketStatus.RESOLVED],
  [TicketStatus.WAITING_CUSTOMER]:  [TicketStatus.IN_PROGRESS],
  [TicketStatus.RESOLVED]:          [TicketStatus.CLOSED],
  [TicketStatus.CLOSED]:            [],
};

export function canTransition(from: TicketStatus, to: TicketStatus): boolean {
  return ALLOWED_TRANSITIONS[from].includes(to);
}

export function getNextStatuses(current: TicketStatus): TicketStatus[] {
  return ALLOWED_TRANSITIONS[current];
}
```

### Permissions

```ts
// domain/rules/permissions.ts
import { Role } from '../enums/role.enum';
import { Ticket } from '../models/ticket.model';
import { UserView } from '../models/user.model';

export function canCreateTicket(role: Role): boolean {
  return role === Role.REQUESTER;
}

export function canViewTicket(user: UserView, ticket: Ticket): boolean {
  if (user.role === Role.ADMIN) return true;
  if (user.role === Role.AGENT) return ticket.assigneeId === user.id;
  return ticket.requesterId === user.id;   // REQUESTER
}

export function canChangeStatus(user: UserView, ticket: Ticket): boolean {
  if (user.role === Role.REQUESTER) return false;
  if (user.role === Role.AGENT) return ticket.assigneeId === user.id;
  return true;   // ADMIN
}

export function canAssignTicket(role: Role): boolean {
  return role === Role.ADMIN;
}

export function canComment(user: UserView, ticket: Ticket): boolean {
  return canViewTicket(user, ticket);
}

export function canExportReport(role: Role): boolean {
  return role === Role.ADMIN;
}
```

### SLA

```ts
// domain/rules/sla.ts
import { TicketStatus } from '../enums/ticket-status.enum';
import { Ticket } from '../models/ticket.model';

export function isOverdue(ticket: Ticket, slaOverdueHours: number): boolean {
  if (ticket.status !== TicketStatus.OPEN) return false;
  const created = new Date(ticket.createdAt).getTime();
  const threshold = Date.now() - slaOverdueHours * 3_600_000;
  return created < threshold;
}
```

### Errors

```ts
// domain/errors.ts
export class PermissionError extends Error {
  override name = 'PermissionError';
}

export class NotFoundError extends Error {
  override name = 'NotFoundError';
}

export class BusinessRuleError extends Error {
  override name = 'BusinessRuleError';
}

export class ValidationError extends Error {
  override name = 'ValidationError';
}

export class AuthError extends Error {
  override name = 'AuthError';
}
```

---

## 5. Persistence Abstraction

### Interface

```ts
// persistence/storage.interface.ts
export interface IStorageAdapter<T extends { id: number }> {
  getAll(): T[];
  getById(id: number): T | null;
  save(item: T): T;                // insert (id === 0) or update
  delete(id: number): void;
  query(predicate: (item: T) => boolean): T[];
  nextId(): number;
}
```

### LocalStorage Implementation

```ts
// persistence/local-storage.adapter.ts
import { IStorageAdapter } from './storage.interface';

export class LocalStorageAdapter<T extends { id: number }> implements IStorageAdapter<T> {
  private readonly dataKey: string;
  private readonly seqKey: string;

  constructor(private prefix: string, private collection: string) {
    this.dataKey = `${prefix}${collection}`;
    this.seqKey  = `${prefix}${collection}_seq`;
  }

  getAll(): T[] {
    const raw = localStorage.getItem(this.dataKey);
    return raw ? JSON.parse(raw) : [];
  }

  getById(id: number): T | null {
    return this.getAll().find(item => item.id === id) ?? null;
  }

  save(item: T): T {
    const items = this.getAll();
    if (item.id === 0) {
      // Insert
      const newId = this.nextId();
      const saved = { ...item, id: newId };
      items.push(saved);
      this.persist(items);
      this.incrementSeq(newId);
      return saved;
    }
    // Update
    const idx = items.findIndex(i => i.id === item.id);
    if (idx !== -1) items[idx] = item;
    this.persist(items);
    return item;
  }

  delete(id: number): void {
    const items = this.getAll().filter(i => i.id !== id);
    this.persist(items);
  }

  query(predicate: (item: T) => boolean): T[] {
    return this.getAll().filter(predicate);
  }

  nextId(): number {
    const raw = localStorage.getItem(this.seqKey);
    return raw ? parseInt(raw, 10) + 1 : 1;
  }

  private persist(items: T[]): void {
    localStorage.setItem(this.dataKey, JSON.stringify(items));
  }

  private incrementSeq(id: number): void {
    localStorage.setItem(this.seqKey, String(id));
  }
}
```

### ID Generator

```ts
// persistence/id-generator.ts
export function generateId(prefix: string, collection: string): number {
  const key = `${prefix}${collection}_seq`;
  const current = parseInt(localStorage.getItem(key) ?? '0', 10);
  const next = current + 1;
  localStorage.setItem(key, String(next));
  return next;
}
```

> **Future migration note:** swap `LocalStorageAdapter` for an `HttpStorageAdapter` that calls a REST API — zero changes needed in services, repositories, or domain.

---

## 6. Repositories

Each repository is an `@Injectable({ providedIn: 'root' })` Angular service.

### UserRepository

```ts
// repositories/user.repository.ts
import { Injectable } from '@angular/core';
import { Role } from '../domain/enums/role.enum';
import { User } from '../domain/models/user.model';
import { LocalStorageAdapter } from '../persistence/local-storage.adapter';
import { environment } from '../../environments/environment';

@Injectable({ providedIn: 'root' })
export class UserRepository {
  private adapter = new LocalStorageAdapter<User>(environment.storagePrefix, 'users');

  create(username: string, passwordHash: string, role: Role): User {
    return this.adapter.save({ id: 0, username, passwordHash, role });
  }

  findByUsername(username: string): User | null {
    return this.adapter.query(u => u.username === username)[0] ?? null;
  }

  getById(id: number): User | null {
    return this.adapter.getById(id);
  }

  listByRole(role: Role): User[] {
    return this.adapter.query(u => u.role === role)
      .sort((a, b) => a.username.localeCompare(b.username));
  }
}
```

### TicketRepository

```ts
// repositories/ticket.repository.ts
import { Injectable } from '@angular/core';
import { TicketStatus } from '../domain/enums/ticket-status.enum';
import { Ticket } from '../domain/models/ticket.model';
import { LocalStorageAdapter } from '../persistence/local-storage.adapter';
import { environment } from '../../environments/environment';

export interface TicketSearchParams {
  status?: TicketStatus;
  requesterId?: number;
  assigneeId?: number;
  q?: string;
  limit?: number;
}

@Injectable({ providedIn: 'root' })
export class TicketRepository {
  private adapter = new LocalStorageAdapter<Ticket>(environment.storagePrefix, 'tickets');

  create(title: string, description: string, requesterId: number,
         status: TicketStatus, createdAt: string, updatedAt: string): Ticket {
    return this.adapter.save({
      id: 0, title, description, status,
      requesterId, assigneeId: null, createdAt, updatedAt,
    });
  }

  getById(id: number): Ticket | null {
    return this.adapter.getById(id);
  }

  updateStatus(id: number, status: TicketStatus, updatedAt: string): void {
    const ticket = this.adapter.getById(id);
    if (ticket) this.adapter.save({ ...ticket, status, updatedAt });
  }

  assign(id: number, assigneeId: number | null, updatedAt: string): void {
    const ticket = this.adapter.getById(id);
    if (ticket) this.adapter.save({ ...ticket, assigneeId, updatedAt });
  }

  search(params: TicketSearchParams): Ticket[] {
    const limit = params.limit ?? 50;
    let results = this.adapter.getAll();

    if (params.status)      results = results.filter(t => t.status === params.status);
    if (params.requesterId) results = results.filter(t => t.requesterId === params.requesterId);
    if (params.assigneeId)  results = results.filter(t => t.assigneeId === params.assigneeId);
    if (params.q) {
      const q = params.q.toLowerCase();
      results = results.filter(t =>
        t.title.toLowerCase().includes(q) || t.description.toLowerCase().includes(q)
      );
    }

    return results
      .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
      .slice(0, limit);
  }

  countByStatus(): Record<string, number> {
    const all = this.adapter.getAll();
    const counts: Record<string, number> = {};
    for (const s of Object.values(TicketStatus)) counts[s] = 0;
    for (const t of all) counts[t.status] = (counts[t.status] ?? 0) + 1;
    return counts;
  }

  listOpenCreatedBefore(isoDate: string): Ticket[] {
    return this.adapter.query(t =>
      t.status === TicketStatus.OPEN && t.createdAt < isoDate
    );
  }
}
```

### CommentRepository

```ts
// repositories/comment.repository.ts
import { Injectable } from '@angular/core';
import { Comment } from '../domain/models/comment.model';
import { LocalStorageAdapter } from '../persistence/local-storage.adapter';
import { environment } from '../../environments/environment';

@Injectable({ providedIn: 'root' })
export class CommentRepository {
  private adapter = new LocalStorageAdapter<Comment>(environment.storagePrefix, 'comments');

  create(ticketId: number, authorId: number, content: string, createdAt: string): Comment {
    return this.adapter.save({ id: 0, ticketId, authorId, content, createdAt });
  }

  listByTicket(ticketId: number): Comment[] {
    return this.adapter.query(c => c.ticketId === ticketId)
      .sort((a, b) => a.createdAt.localeCompare(b.createdAt));
  }
}
```

---

## 7. Services (Business Logic)

> All business rules live here. **Components never contain business logic.**

### AuthService

```ts
// services/auth.service.ts
import { Injectable } from '@angular/core';
import { BehaviorSubject, Observable } from 'rxjs';
import { Role } from '../domain/enums/role.enum';
import { User, UserView } from '../domain/models/user.model';
import { AuthError } from '../domain/errors';
import { UserRepository } from '../repositories/user.repository';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private currentUser$ = new BehaviorSubject<UserView | null>(this.loadSession());

  constructor(private users: UserRepository) {}

  get user$(): Observable<UserView | null> {
    return this.currentUser$.asObservable();
  }

  get currentUser(): UserView | null {
    return this.currentUser$.value;
  }

  async register(username: string, password: string, role: Role): Promise<UserView> {
    if (!username.trim()) throw new AuthError('Username cannot be empty.');
    if (!password.trim()) throw new AuthError('Password cannot be empty.');

    const existing = this.users.findByUsername(username.trim());
    if (existing) throw new AuthError('Username already exists.');

    const hash = await this.hashPassword(password);
    const user = this.users.create(username.trim(), hash, role);
    return { id: user.id, username: user.username, role: user.role };
  }

  async login(username: string, password: string): Promise<UserView> {
    if (!username.trim()) throw new AuthError('Username cannot be empty.');
    if (!password.trim()) throw new AuthError('Password cannot be empty.');

    const user = this.users.findByUsername(username.trim());
    if (!user) throw new AuthError('Invalid credentials.');

    const valid = await this.verifyPassword(password, user.passwordHash);
    if (!valid) throw new AuthError('Invalid credentials.');

    const view: UserView = { id: user.id, username: user.username, role: user.role };
    this.saveSession(view);
    this.currentUser$.next(view);
    return view;
  }

  logout(): void {
    localStorage.removeItem('hd_session');
    this.currentUser$.next(null);
  }

  // --- Password hashing (Web Crypto API) ---

  private async hashPassword(password: string): Promise<string> {
    const salt = crypto.getRandomValues(new Uint8Array(16));
    const key = await this.deriveKey(password, salt);
    const hashBuffer = await crypto.subtle.exportKey('raw', key);
    const hashHex = this.bufToHex(new Uint8Array(hashBuffer));
    const saltHex = this.bufToHex(salt);
    return `${saltHex}:${hashHex}`;
  }

  private async verifyPassword(password: string, stored: string): Promise<boolean> {
    const [saltHex, expectedHex] = stored.split(':');
    const salt = this.hexToBuf(saltHex);
    const key = await this.deriveKey(password, salt);
    const hashBuffer = await crypto.subtle.exportKey('raw', key);
    const actualHex = this.bufToHex(new Uint8Array(hashBuffer));
    return actualHex === expectedHex;
  }

  private async deriveKey(password: string, salt: Uint8Array): Promise<CryptoKey> {
    const enc = new TextEncoder();
    const keyMaterial = await crypto.subtle.importKey(
      'raw', enc.encode(password), 'PBKDF2', false, ['deriveBits', 'deriveKey']
    );
    return crypto.subtle.deriveKey(
      { name: 'PBKDF2', salt, iterations: 100_000, hash: 'SHA-256' },
      keyMaterial,
      { name: 'AES-GCM', length: 256 },
      true, ['encrypt']
    );
  }

  private bufToHex(buf: Uint8Array): string {
    return Array.from(buf).map(b => b.toString(16).padStart(2, '0')).join('');
  }

  private hexToBuf(hex: string): Uint8Array {
    const bytes = hex.match(/.{2}/g)!.map(h => parseInt(h, 16));
    return new Uint8Array(bytes);
  }

  private saveSession(user: UserView): void {
    localStorage.setItem('hd_session', JSON.stringify(user));
  }

  private loadSession(): UserView | null {
    const raw = localStorage.getItem('hd_session');
    return raw ? JSON.parse(raw) : null;
  }
}
```

### TicketService

```ts
// services/ticket.service.ts
import { Injectable } from '@angular/core';
import { Role } from '../domain/enums/role.enum';
import { TicketStatus } from '../domain/enums/ticket-status.enum';
import { Ticket, TicketView } from '../domain/models/ticket.model';
import { Comment } from '../domain/models/comment.model';
import { UserView } from '../domain/models/user.model';
import {
  BusinessRuleError, NotFoundError, PermissionError, ValidationError
} from '../domain/errors';
import {
  canViewTicket, canCreateTicket, canChangeStatus, canAssignTicket, canComment
} from '../domain/rules/permissions';
import { canTransition, getNextStatuses } from '../domain/rules/status-transitions';
import { isOverdue } from '../domain/rules/sla';
import { TicketRepository } from '../repositories/ticket.repository';
import { CommentRepository } from '../repositories/comment.repository';
import { UserRepository } from '../repositories/user.repository';
import { environment } from '../../environments/environment';

@Injectable({ providedIn: 'root' })
export class TicketService {

  constructor(
    private tickets: TicketRepository,
    private comments: CommentRepository,
    private users: UserRepository,
  ) {}

  createTicket(actor: UserView, title: string, description: string): Ticket {
    if (!canCreateTicket(actor.role))
      throw new PermissionError('Only REQUESTER can create tickets.');
    if (!title.trim())       throw new ValidationError('Title cannot be empty.');
    if (!description.trim()) throw new ValidationError('Description cannot be empty.');

    const now = new Date().toISOString();
    return this.tickets.create(title.trim(), description.trim(),
                               actor.id, TicketStatus.OPEN, now, now);
  }

  listTickets(actor: UserView, opts?: {
    status?: TicketStatus; q?: string; limit?: number;
  }): TicketView[] {
    const params: any = { ...opts };

    if (actor.role === Role.AGENT)     params.assigneeId  = actor.id;
    if (actor.role === Role.REQUESTER) params.requesterId = actor.id;

    const items = this.tickets.search(params);
    return items.map(t => ({ ticket: t, overdue: isOverdue(t, environment.slaOverdueHours) }));
  }

  getTicket(actor: UserView, ticketId: number): TicketView {
    const t = this.tickets.getById(ticketId);
    if (!t) throw new NotFoundError('Ticket not found.');
    if (!canViewTicket(actor, t))
      throw new PermissionError('You do not have access to this ticket.');
    return { ticket: t, overdue: isOverdue(t, environment.slaOverdueHours) };
  }

  listComments(actor: UserView, ticketId: number): Comment[] {
    this.getTicket(actor, ticketId);   // permission check
    return this.comments.listByTicket(ticketId);
  }

  addComment(actor: UserView, ticketId: number, content: string): Comment {
    if (!content.trim()) throw new ValidationError('Comment cannot be empty.');
    const t = this.tickets.getById(ticketId);
    if (!t) throw new NotFoundError('Ticket not found.');
    if (!canComment(actor, t))
      throw new PermissionError('You cannot comment on this ticket.');

    const now = new Date().toISOString();
    return this.comments.create(t.id, actor.id, content.trim(), now);
  }

  assignTicket(actor: UserView, ticketId: number, assigneeUsername: string): void {
    if (!canAssignTicket(actor.role))
      throw new PermissionError('Only ADMIN can assign tickets.');
    const t = this.tickets.getById(ticketId);
    if (!t) throw new NotFoundError('Ticket not found.');

    const assignee = this.users.findByUsername(assigneeUsername);
    if (!assignee) throw new NotFoundError('Assignee user not found.');
    if (assignee.role !== Role.AGENT)
      throw new BusinessRuleError('Assignee must have role AGENT.');

    const now = new Date().toISOString();
    this.tickets.assign(t.id, assignee.id, now);
  }

  changeStatus(actor: UserView, ticketId: number, newStatus: TicketStatus): void {
    const t = this.tickets.getById(ticketId);
    if (!t) throw new NotFoundError('Ticket not found.');
    if (!canChangeStatus(actor, t))
      throw new PermissionError('You cannot change the status of this ticket.');
    if (!canTransition(t.status, newStatus))
      throw new BusinessRuleError(
        `Invalid status transition: ${t.status} → ${newStatus}`
      );

    const now = new Date().toISOString();
    this.tickets.updateStatus(t.id, newStatus, now);
  }

  getNextStatuses(ticketId: number): TicketStatus[] {
    const t = this.tickets.getById(ticketId);
    if (!t) return [];
    return getNextStatuses(t.status);
  }
}
```

### ReportService

```ts
// services/report.service.ts
import { Injectable } from '@angular/core';
import { Role } from '../domain/enums/role.enum';
import { TicketStatus } from '../domain/enums/ticket-status.enum';
import { UserView } from '../domain/models/user.model';
import { PermissionError } from '../domain/errors';
import { TicketRepository } from '../repositories/ticket.repository';
import { environment } from '../../environments/environment';

export interface Metrics {
  byStatus: Record<string, number>;
  overdueOpen: number;
}

@Injectable({ providedIn: 'root' })
export class ReportService {

  constructor(private tickets: TicketRepository) {}

  computeMetrics(actor: UserView): Metrics {
    if (actor.role !== Role.ADMIN)
      throw new PermissionError('Only ADMIN can view metrics.');

    const byStatus = this.tickets.countByStatus();
    const cutoff = new Date(
      Date.now() - environment.slaOverdueHours * 3_600_000
    ).toISOString();
    const overdueOpen = this.tickets.listOpenCreatedBefore(cutoff).length;

    return { byStatus, overdueOpen };
  }

  exportCsv(actor: UserView): void {
    const metrics = this.computeMetrics(actor);

    const rows = [['metric', 'value']];
    for (const s of Object.values(TicketStatus)) {
      rows.push([`tickets_${s.toLowerCase()}`, String(metrics.byStatus[s] ?? 0)]);
    }
    rows.push(['overdue_open', String(metrics.overdueOpen)]);

    const csv = rows.map(r => r.join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement('a');
    a.href     = url;
    a.download = `helpdesk_report_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }
}
```

---

## 8. State Management

Lightweight approach — **no NgRx**. Sufficient for this scale:

| State | Implementation | Persisted? |
|-------|----------------|------------|
| Current user | `BehaviorSubject<UserView \| null>` in `AuthService` | Yes (`hd_session` in localStorage) |
| All entity data | Read fresh from `localStorage` on each service call | Yes (via `LocalStorageAdapter`) |

- Session survives page refresh.
- No complex store synchronization — data is always read from the single source of truth (localStorage).
- Observable `user$` allows components and guards to react to auth changes.

---

## 9. Routing

```ts
// app.routes.ts
import { Routes } from '@angular/router';
import { authGuard } from './guards/auth.guard';
import { roleGuard } from './guards/role.guard';
import { Role } from './domain/enums/role.enum';

import { LoginComponent }        from './pages/login/login.component';
import { TicketListComponent }   from './pages/ticket-list/ticket-list.component';
import { TicketCreateComponent } from './pages/ticket-create/ticket-create.component';
import { TicketDetailComponent } from './pages/ticket-detail/ticket-detail.component';
import { ReportsComponent }      from './pages/reports/reports.component';

export const routes: Routes = [
  { path: 'login', component: LoginComponent },
  {
    path: '',
    canActivate: [authGuard],
    children: [
      { path: '',             redirectTo: 'tickets', pathMatch: 'full' },
      { path: 'tickets',      component: TicketListComponent },
      { path: 'tickets/new',  component: TicketCreateComponent,
                               canActivate: [roleGuard(Role.REQUESTER)] },
      { path: 'tickets/:id',  component: TicketDetailComponent },
      { path: 'reports',      component: ReportsComponent,
                               canActivate: [roleGuard(Role.ADMIN)] },
    ],
  },
  { path: '**', redirectTo: 'login' },
];
```

### Guards

**`authGuard`** — functional guard:
- Checks `AuthService.currentUser`.
- If `null` → redirects to `/login`.

**`roleGuard(requiredRole)`** — functional guard factory:
- Checks `AuthService.currentUser.role === requiredRole`.
- If mismatch → redirects to `/tickets`.

---

## 10. UI Pages & Flows

### 10.1 Login Page (`/login`)

**Flow:**
1. Form with `username` and `password` fields.
2. On submit → calls `AuthService.login(username, password)`.
3. On success → `router.navigate(['/tickets'])`.
4. On error → display inline error message.
5. Optional "Register" tab with username + password + role selector for demo convenience.

**Component responsibilities:** Only collects input and displays errors. All logic delegated to `AuthService`.

---

### 10.2 Ticket List (`/tickets`)

**Flow:**
1. On init → calls `TicketService.listTickets(currentUser, filters)`.
2. Filter bar:
   - Status dropdown (all statuses + "All").
   - Free-text search input (searches title/description).
3. Table columns: **ID** | **Title** | **Status** (colored badge) | **Overdue** (YES/NO) | **Created** | **Assignee**.
4. Row click → navigates to `/tickets/:id`.
5. If `currentUser.role === REQUESTER` → show **"New Ticket"** button → navigates to `/tickets/new`.

**Role-specific behavior:**
- **REQUESTER:** sees only own tickets.
- **AGENT:** sees only assigned tickets.
- **ADMIN:** sees all tickets.

---

### 10.3 Create Ticket (`/tickets/new`) — REQUESTER only

**Flow:**
1. Reactive form: `title` (required), `description` (required textarea).
2. On submit → calls `TicketService.createTicket(currentUser, title, description)`.
3. On success → navigates to `/tickets/:newId`.
4. Validation errors displayed inline.

---

### 10.4 Ticket Detail (`/tickets/:id`)

**Flow:**
1. On init → calls `TicketService.getTicket(currentUser, id)`.
2. Header: title, status badge, overdue indicator, requester name, assignee name, timestamps.
3. Description section.
4. Comments list (chronological).
5. **"Add Comment"** form — visible to anyone with view permission.

**Admin actions:**
- **"Assign"** button → opens dropdown of agents (from `UserRepository.listByRole(AGENT)`).
- Calls `TicketService.assignTicket(currentUser, ticketId, selectedUsername)`.

**Agent / Admin status actions:**
- Shows only valid next statuses (from `getNextStatuses(current)`).
- One button per valid transition.
- On click → calls `TicketService.changeStatus(currentUser, ticketId, newStatus)`.

---

### 10.5 Reports Page (`/reports`) — ADMIN only

**Flow:**
1. On init → calls `ReportService.computeMetrics(currentUser)`.
2. Dashboard cards: ticket count per status + overdue count.
3. **"Export CSV"** button → calls `ReportService.exportCsv(currentUser)` → triggers browser download.

---

## 11. Validation & Error Handling

### Form Validators

```ts
// shared/validators/form-validators.ts
import { AbstractControl, ValidationErrors, ValidatorFn } from '@angular/forms';

export function requireNonEmpty(fieldName: string): ValidatorFn {
  return (control: AbstractControl): ValidationErrors | null => {
    const value = (control.value ?? '').trim();
    return value.length > 0 ? null : { required: `${fieldName} cannot be empty.` };
  };
}
```

### Error Strategy

| Error Type         | Source                    | Component Handling           |
| ------------------ | ------------------------- | ---------------------------- |
| `ValidationError`  | Service / form validators | Inline field error messages  |
| `PermissionError`  | Service layer             | Toast / alert notification   |
| `NotFoundError`    | Service layer             | Redirect to 404 or toast     |
| `BusinessRuleError`| Service layer             | Toast / inline alert         |
| `AuthError`        | AuthService               | Inline on login form         |

Components wrap service calls in `try/catch` and display errors via a shared notification mechanism (e.g., a simple toast component or Angular Material snackbar).

---

## 12. Seed Data

On first load (empty localStorage), automatically seed demo users:

| Username     | Password   | Role      |
| ------------ | ---------- | --------- |
| `admin`      | `admin123` | ADMIN     |
| `agent1`     | `agent123` | AGENT     |
| `requester1` | `req123`   | REQUESTER |

```ts
// persistence/seed-data.ts
import { Role } from '../domain/enums/role.enum';
import { AuthService } from '../services/auth.service';
import { environment } from '../../environments/environment';

export async function seedIfEmpty(auth: AuthService): Promise<void> {
  const key = `${environment.storagePrefix}users`;
  const raw = localStorage.getItem(key);
  if (raw && JSON.parse(raw).length > 0) return;

  console.log('Seeding initial users...');
  await auth.register('admin',      'admin123', Role.ADMIN);
  await auth.register('agent1',     'agent123', Role.AGENT);
  await auth.register('requester1', 'req123',   Role.REQUESTER);
  console.log('Seeded: admin/admin123, agent1/agent123, requester1/req123');
}
```

Invoked from `app.component.ts` `ngOnInit()` or an `APP_INITIALIZER` provider.

---

## 13. Configuration

```ts
// environments/environment.ts
export const environment = {
  slaOverdueHours: 48,       // matches Python AppConfig.sla_overdue_hours
  storagePrefix: 'hd_',      // localStorage key prefix for all collections
};
```

---

## 14. Python → Angular Mapping

| Python Layer                        | Angular Equivalent                        | Notes                                      |
| ----------------------------------- | ----------------------------------------- | ------------------------------------------ |
| `domain/enums.py`                   | `domain/enums/*.enum.ts`                  | TypeScript string enums                    |
| `domain/models.py`                  | `domain/models/*.model.ts`                | Interfaces (immutable by convention)       |
| `ALLOWED_TRANSITIONS` dict          | `domain/rules/status-transitions.ts`      | Pure function + constant map               |
| `_ensure_can_view` + perm checks    | `domain/rules/permissions.ts`             | Pure functions, no Angular deps            |
| `is_overdue()`                      | `domain/rules/sla.ts`                     | Pure function                              |
| `db.py` + `Database` class          | `persistence/local-storage.adapter.ts`    | Swappable via `IStorageAdapter<T>`         |
| `repository/*.py`                   | `repositories/*.repository.ts`            | `@Injectable` services using adapter       |
| `services/auth_service.py`          | `services/auth.service.ts`               | Web Crypto SHA-256 for password hash       |
| `services/ticket_service.py`        | `services/ticket.service.ts`             | 1:1 method mapping                         |
| `services/report_service.py`        | `services/report.service.ts`             | CSV via `Blob` + browser download          |
| `utils/validators.py`              | `shared/validators/form-validators.ts`    | Reusable `ValidatorFn` wrappers            |
| `utils/security.py`                | Inline in `auth.service.ts`              | Web Crypto API (PBKDF2 + SHA-256)          |
| `config.py` (`AppConfig`)           | `environments/environment.ts`            | Build-time constants                       |
| `cli/menu.py` (`CliApp`)            | `pages/*` components                     | Routed components, presentation only       |
| `app.py` (wiring + `main()`)        | `app.config.ts` + `main.ts`             | `provideRouter`, DI providers              |

---

## 15. Architectural Constraints

> These constraints mirror the Python codebase's Clean Architecture and are preserved in Angular.

1. **Domain layer is framework-agnostic** — zero Angular imports in `domain/`. Pure TypeScript only.
2. **Repositories only contain persistence logic** — no business rules, no validation.
3. **Services contain all business rules** — permission checks, status transitions, SLA computation, validation.
4. **Components contain only presentation** — no direct storage access, no business logic.
5. **Persistence is abstracted** — swap `LocalStorageAdapter` for `HttpAdapter` when migrating to a backend with zero changes to services or domain.
6. **SOLID principles** — single responsibility per file, open for extension via adapter interface, dependency injection throughout.
7. **No global state** — all state flows through injectable services and observables.
8. **Type hints everywhere** — strict TypeScript with full typing on all models, service signatures, and return types.
