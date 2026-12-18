import { Composition } from "remotion";
import { SoilErosionValidation } from "./SoilErosionValidation";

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
    </>
  );
};
