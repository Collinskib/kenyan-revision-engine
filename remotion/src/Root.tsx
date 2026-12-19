import { Composition } from "remotion";
import { SoilErosionValidation } from "./SoilErosionValidation";
import { FormatVideo } from "./FormatVideo";
import { scriptData } from "./generated/format-script";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="SoilErosionValidation"
        component={SoilErosionValidation}
        durationInFrames={630}
        fps={30}
        width={1280}
        height={720}
        defaultProps={{}}
      />
      <Composition
        id="FormatVideo"
        component={FormatVideo}
        durationInFrames={scriptData.timing.duration_frames}
        fps={30}
        width={1280}
        height={720}
        defaultProps={{}}
      />
    </>
  );
};
