import { describe, it, expect } from "vitest";
import { ProjectSchema, CommunitySchema } from "./projects";

describe("Project schemas", () => {
  describe("ProjectSchema", () => {
    it("should parse a complete project", () => {
      const result = ProjectSchema.parse({
        id: "proj-123",
        name: "Human AI Futures",
        description: "Exploring the intersection of humanity and AI",
        signal_count: 1247,
        community_count: 24,
        created_at: "2024-01-15T10:30:00Z",
        updated_at: "2024-03-09T14:20:00Z",
      });

      expect(result.name).toBe("Human AI Futures");
      expect(result.signal_count).toBe(1247);
      expect(result.community_count).toBe(24);
    });

    it("should default description to null and counts to 0", () => {
      const result = ProjectSchema.parse({
        id: "proj-new",
        name: "New Project",
        created_at: "2024-03-09T10:00:00Z",
        updated_at: "2024-03-09T10:00:00Z",
      });

      expect(result.description).toBeNull();
      expect(result.signal_count).toBe(0);
      expect(result.community_count).toBe(0);
    });
  });

  describe("CommunitySchema", () => {
    it("should parse a community with sub-communities", () => {
      const result = CommunitySchema.parse({
        id: "comm-456",
        name: "Ethics & Regulation",
        level: 0,
        signal_count: 121,
        sub_community_count: 8,
        parent_community_id: null,
        thumbnail_urls: [
          "/images/img1.png",
          "/images/img2.png",
          "/images/img3.png",
          "/images/img4.png",
        ],
      });

      expect(result.name).toBe("Ethics & Regulation");
      expect(result.level).toBe(0);
      expect(result.sub_community_count).toBe(8);
      expect(result.parent_community_id).toBeNull();
      expect(result.thumbnail_urls).toHaveLength(4);
    });

    it("should parse a leaf community with parent", () => {
      const result = CommunitySchema.parse({
        id: "comm-789",
        name: "EU AI Act",
        level: 1,
        signal_count: 15,
        sub_community_count: 0,
        parent_community_id: "comm-456",
        thumbnail_urls: [],
      });

      expect(result.parent_community_id).toBe("comm-456");
      expect(result.sub_community_count).toBe(0);
      expect(result.thumbnail_urls).toEqual([]);
    });

    it("should default thumbnail_urls to empty array", () => {
      const result = CommunitySchema.parse({
        id: "comm-minimal",
        name: "Minimal Community",
        level: 0,
        signal_count: 5,
        sub_community_count: 0,
        parent_community_id: null,
      });

      expect(result.thumbnail_urls).toEqual([]);
    });
  });
});
